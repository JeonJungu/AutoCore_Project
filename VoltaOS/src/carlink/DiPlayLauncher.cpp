#include "DiPlayLauncher.h"

#include <QCoreApplication>
#include <QDir>
#include <QFileInfo>
#include <QNetworkProxy>
#include <QProcessEnvironment>
#include <QRegularExpression>
#include <QSettings>
#include <QStandardPaths>
#include <QTcpSocket>
#include <QTimer>

DiPlayLauncher::DiPlayLauncher(QObject *parent) : QObject(parent)
{
    const QDir folder(QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation)
                      + QStringLiteral("/voltaos/diplay"));
    const QSettings config(folder.filePath(QStringLiteral("launcher.ini")), QSettings::IniFormat);
    m_openXPlay = config.contains(QStringLiteral("OpenXPlay/url"));
    if (m_openXPlay) {
        const QUrl url(config.value(QStringLiteral("OpenXPlay/url")).toString(), QUrl::StrictMode);
        if (url.isValid() && url.scheme() == QStringLiteral("https") && !url.host().isEmpty()
            && url.userInfo().isEmpty()) {
            m_relayUrl = url;
            m_program = QStandardPaths::findExecutable(QStringLiteral("chromium"));
            const QString profile = folder.filePath(QStringLiteral("openxplay-chromium"));
            m_arguments = {QStringLiteral("--ozone-platform=wayland"),
                           QStringLiteral("--class=org.voltaos.diplay"),
                           QStringLiteral("--no-first-run"),
                           QStringLiteral("--no-default-browser-check"),
                           QStringLiteral("--disable-background-mode"),
                           QStringLiteral("--user-data-dir=") + profile,
                           QStringLiteral("--kiosk"),
                           url.toString(QUrl::FullyEncoded)};
        }
    } else {
        configureDiPlay(folder, config);
    }

    connect(&m_process, &QProcess::stateChanged, this, &DiPlayLauncher::runningChanged);
    connect(&m_process, &QProcess::readyReadStandardOutput, this, [this] { m_process.readAllStandardOutput(); });
    const auto collectError = [this] {
        m_diagnostics = (m_diagnostics + m_process.readAllStandardError()).right(4096);
    };
    connect(&m_process, &QProcess::readyReadStandardError, this, collectError);
    connect(&m_process, &QProcess::errorOccurred, this, [this](QProcess::ProcessError error) {
        if (error == QProcess::FailedToStart) setError(tr("Wireless CarPlay could not start."));
    });
    connect(&m_process, &QProcess::finished, this, [this, collectError](int code, QProcess::ExitStatus status) {
        collectError();
        if (m_stopping) return;
        if (status == QProcess::NormalExit && code == 0) return;
        if (!m_openXPlay && m_diagnostics.contains("No provisioned CarPlay authenticator")) {
            setError(tr("The CarPlay authenticator is unavailable."));
        } else {
            setError(tr("Wireless CarPlay could not connect."));
        }
    });
}

void DiPlayLauncher::configureDiPlay(const QDir &folder, const QSettings &config)
{
    const QString name = QStringLiteral("VoltaDiPlayLinkCheck");
    const auto sibling = QDir(QCoreApplication::applicationDirPath()).filePath(name);
    m_program = QFileInfo(sibling).isExecutable() ? sibling : QStandardPaths::findExecutable(name);
    const auto file = [&](const QString &key, const QString &defaultName) {
        const QFileInfo info(folder.absoluteFilePath(config.value(key, defaultName).toString()));
        return info.isFile() && info.isReadable() ? info.absoluteFilePath() : QString();
    };
    const QString javaSetting = config.value(QStringLiteral("java"), QStringLiteral("java")).toString();
    const QString java = QDir::isAbsolutePath(javaSetting) && QFileInfo(javaSetting).isExecutable()
        ? javaSetting : QStandardPaths::findExecutable(javaSetting);
    const QString device = config.value(QStringLiteral("device")).toString();
    static const QRegularExpression devicePath(
        QStringLiteral("^/org/bluez/hci[0-9]+/dev_(?:[0-9A-Fa-f]{2}_){5}[0-9A-Fa-f]{2}$"));
    const QString backend = file(QStringLiteral("backend"), QStringLiteral("diplay-link-check.jar"));
    const QString identity = file(QStringLiteral("identity"), QStringLiteral("identity.properties"));
    QString provider = file(QStringLiteral("provider"), QStringLiteral("provider.jar"));
    if (provider.isEmpty() && !identity.isEmpty() &&
        QFileInfo(QFileInfo(identity).dir().filePath(QStringLiteral("software-signer.properties"))).isReadable()) {
        provider = QStringLiteral("-");
    }
    const QString endpoint = file(QStringLiteral("endpoint"), QStringLiteral("endpoint.properties"));
    const QString bcprov = file(QStringLiteral("bcprov"), QStringLiteral("bcprov.jar"));
    const QString jmdns = file(QStringLiteral("jmdns"), QStringLiteral("jmdns.jar"));
    const QString slf4j = file(QStringLiteral("slf4j"), QStringLiteral("slf4j-api.jar"));
    if (!java.isEmpty() && devicePath.match(device).hasMatch() && !backend.isEmpty() &&
        !identity.isEmpty() && !provider.isEmpty() && !endpoint.isEmpty() && !bcprov.isEmpty() &&
        !jmdns.isEmpty() && !slf4j.isEmpty()) {
        m_arguments = {java, backend, device, QStringLiteral("--handoff"),
                       identity, provider, endpoint, bcprov, jmdns, slf4j, QStringLiteral("--view")};
    }
}

void DiPlayLauncher::start()
{
    if (!configured() || running()) return;
    m_stopping = false;
    m_diagnostics.clear();
    setError({});
    if (m_openXPlay) {
        probeRelay();
        return;
    }
    startProcess();
}

void DiPlayLauncher::probeRelay()
{
    auto *probe = new QTcpSocket(this);
    probe->setProxy(QNetworkProxy::NoProxy);
    m_probe = probe;
    emit runningChanged();
    connect(probe, &QTcpSocket::connected, this, [this] { finishProbe(true); });
    connect(probe, &QTcpSocket::errorOccurred, this, [this] { finishProbe(false); });
    QTimer::singleShot(2500, probe, [this, probe] {
        if (m_probe == probe) finishProbe(false);
    });
    probe->connectToHost(m_relayUrl.host(), m_relayUrl.port(443));
}

void DiPlayLauncher::finishProbe(bool ready)
{
    auto *probe = m_probe;
    m_probe = nullptr;
    probe->disconnect(this);
    probe->abort();
    probe->deleteLater();
    if (ready) {
        startProcess();
    } else if (!m_stopping) {
        setError(tr("The CarPlay receiver is not ready. Check receiver setup and CarPlay authentication, then try again."));
    }
    emit runningChanged();
}

void DiPlayLauncher::startProcess()
{
    auto environment = QProcessEnvironment::systemEnvironment();
    environment.insert(QStringLiteral("WAYLAND_DISPLAY"), QStringLiteral("wayland-volta"));
    if (!m_openXPlay) {
        environment.insert(QStringLiteral("QT_QPA_PLATFORM"), QStringLiteral("wayland"));
        environment.insert(QStringLiteral("VOLTA_DIPLAY_EMBEDDED"), QStringLiteral("1"));
    }
    m_process.setProcessEnvironment(environment);
    m_process.start(m_program, m_arguments);
}

void DiPlayLauncher::stop()
{
    if (!running() || m_stopping) return;
    m_stopping = true;
    if (m_probe) {
        finishProbe(false);
        return;
    }
    m_process.terminate();
    QTimer::singleShot(2000, this, [this] {
        if (m_stopping && running()) m_process.kill();
    });
}

void DiPlayLauncher::setError(const QString &error)
{
    if (m_error == error) return;
    m_error = error;
    emit errorChanged();
}
