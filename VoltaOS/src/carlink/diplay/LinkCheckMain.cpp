#include "../DiPlayBluetooth.h"
#include "../DiPlayHotspot.h"
#include "../DiPlayVideoChannel.h"
#include "SocketRelay.h"

#include <QCoreApplication>
#include <QDataStream>
#include <QFileInfo>
#include <QGuiApplication>
#include <QProcess>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQuickView>
#include <QRegularExpression>
#include <QTimer>
#include <QVideoSink>
#include <memory>

namespace {
const QString WorkerClass = QStringLiteral("org.voltaos.diplay.Iap2LinkCheckKt");

bool startHotspot(DiPlayHotspot &hotspot, const QStringList &args, const QString &classpath, QString &error)
{
    QProcess preflight;
    preflight.start(args.at(1), {QStringLiteral("-cp"), classpath, WorkerClass,
        QStringLiteral("--hotspot-preflight"), args.at(5), args.at(7)});
    if (!preflight.waitForFinished(10000)) {
        preflight.kill();
        preflight.waitForFinished(2000);
        error = QStringLiteral("CarPlay hotspot preflight did not finish");
        return false;
    }
    if (preflight.exitStatus() != QProcess::NormalExit || preflight.exitCode() != 0) {
        const auto reason = preflight.readAllStandardError().trimmed();
        error = reason == "No provisioned CarPlay authenticator"
            ? QStringLiteral("No provisioned CarPlay authenticator")
            : QStringLiteral("CarPlay authenticator or wireless configuration failed preflight");
        return false;
    }
    const auto raw = preflight.readAllStandardOutput();
    QDataStream input(raw);
    QStringList settings;
    for (const quint32 limit : {15u, 32u, 63u}) {
        quint32 size = 0;
        input >> size;
        if (size == 0 || size > limit) break;
        QByteArray value(static_cast<int>(size), '\0');
        if (input.readRawData(value.data(), value.size()) != value.size()) break;
        settings.append(QString::fromUtf8(value));
    }
    quint32 channel = 0;
    if (settings.size() != 3 || (input >> channel).status() != QDataStream::Ok || !input.atEnd() || channel > 177) {
        error = QStringLiteral("CarPlay hotspot preflight returned invalid settings");
        return false;
    }
    return hotspot.start(settings.at(0), settings.at(1), settings.at(2), static_cast<int>(channel), &error);
}
}

int main(int argc, char **argv)
{
    const bool showVideo = argc == 12 && QByteArray(argv[11]) == "--view";
    std::unique_ptr<QCoreApplication> application;
    if (showVideo) {
        application = std::make_unique<QGuiApplication>(argc, argv);
        QGuiApplication::setDesktopFileName(QStringLiteral("org.voltaos.diplay"));
    } else {
        application = std::make_unique<QCoreApplication>(argc, argv);
    }
    const bool embedded = qEnvironmentVariableIntValue("VOLTA_DIPLAY_EMBEDDED") == 1;
    auto &app = *application;
    const auto args = app.arguments();
    const bool verifyAuth = args.size() == 7 && args.at(4) == QStringLiteral("--verify-auth");
    const bool handoff = (args.size() == 11 || showVideo) && args.at(4) == QStringLiteral("--handoff");
    static const QRegularExpression devicePath(
        QStringLiteral("^/org/bluez/hci[0-9]+/dev_(?:[0-9A-Fa-f]{2}_){5}[0-9A-Fa-f]{2}$"));
    if ((args.size() != 4 && !verifyAuth && !handoff) || !devicePath.match(args.value(3)).hasMatch()) {
        qCritical("Usage: VoltaDiPlayLinkCheck <java> <diplay-link-check.jar> <BlueZ device object path>"
                  " [--verify-auth <identity.properties> <provider.jar>"
                  " | --handoff <identity.properties> <provider.jar> <endpoint.properties>"
                  " <bcprov.jar> <jmdns.jar> <slf4j-api.jar> [--view]]");
        return 2;
    }
    if ((verifyAuth || handoff) && (!QFileInfo(args.at(5)).isReadable() ||
        (args.at(6) != QStringLiteral("-") && !QFileInfo(args.at(6)).isReadable()))) {
        qCritical("CarPlay identity configuration or authenticator provider is unreadable");
        return 2;
    }
    if (handoff) {
        for (int index = 7; index <= 10; ++index) {
            if (QFileInfo(args.at(index)).isReadable()) continue;
            qCritical("CarPlay endpoint configuration or runtime library is unreadable");
            return 2;
        }
    }

    QString classpath;
    if (verifyAuth || handoff) {
        classpath = args.at(2);
        if (args.at(6) != QStringLiteral("-")) classpath += QLatin1Char(':') + args.at(6);
    }
    if (handoff) classpath += QLatin1Char(':') + args.mid(8, 3).join(QLatin1Char(':'));
    DiPlayHotspot hotspot;
    DiPlayBluetooth bluetooth;
    SocketRelay relay;
    DiPlayVideoChannel video;
    QVideoSink videoSink;
    std::unique_ptr<QQuickView> view;
    QProcess worker;
    QTimer startupTimeout;
    startupTimeout.setSingleShot(true);
    bool workerLaunched = false;
    bool videoReceived = false;
    if (handoff) {
        if (showVideo) {
            view = std::make_unique<QQuickView>();
            view->setTitle(embedded ? QStringLiteral("Volta Wireless CarPlay") : QStringLiteral("CarPlay"));
            view->setResizeMode(QQuickView::SizeRootObjectToView);
            view->rootContext()->setContextProperty(QStringLiteral("carPlayChannel"), &video);
            view->setSource(QUrl(QStringLiteral("qrc:/volta/diplay/CarPlayView.qml")));
            if (view->status() == QQuickView::Error) return 1;
            QObject::connect(view->engine(), &QQmlEngine::quit, &app, &QCoreApplication::quit);
        } else {
            video.setSink(&videoSink);
        }
        QObject::connect(&video, &DiPlayVideoChannel::frameDecoded, &app, [&] {
            if (videoReceived) return;
            videoReceived = true;
            startupTimeout.stop();
            qInfo("CarPlay video reached the Qt video sink");
            if (view && embedded) view->show();
            else if (view) view->showFullScreen();
        });
    }
    worker.setProcessChannelMode(QProcess::ForwardedChannels);
    const auto fail = [&app](const QString &reason) {
        qCritical("%s", qPrintable(reason));
        app.exit(1);
    };
    QObject::connect(&bluetooth, &DiPlayBluetooth::connected, &app, [&](int descriptor) {
        const QString socket = relay.start(descriptor);
        if (socket.isEmpty()) return fail(QStringLiteral("Cannot open the local iAP2 relay"));
        workerLaunched = true;
        if (verifyAuth || handoff) {
            QStringList workerArgs{
                QStringLiteral("-cp"), classpath,
                WorkerClass, socket,
                args.at(4), args.at(5)
            };
            if (handoff) {
                const auto videoSocket = video.listen();
                if (videoSocket.isEmpty()) return fail(QStringLiteral("Cannot open the local CarPlay video socket"));
                const auto phone = args.at(3).section(QLatin1Char('/'), -1).mid(4).replace('_', ':');
                workerArgs << args.at(7) << videoSocket << phone;
            }
            worker.start(args.at(1), workerArgs);
        } else {
            worker.start(args.at(1), {QStringLiteral("-jar"), args.at(2), socket});
        }
    });
    QObject::connect(&bluetooth, &DiPlayBluetooth::connectionFailed, &app, fail);
    QObject::connect(&bluetooth, &DiPlayBluetooth::disconnected, &app, [&] {
        // Once launched, the worker sees RFCOMM EOF through the relay and reports its result.
        if (!workerLaunched) fail(QStringLiteral("Bluetooth disconnected before iAP2 started"));
    });
    QObject::connect(&relay, &SocketRelay::failed, &app, [&] {
        fail(QStringLiteral("Bluetooth relay failed"));
    });
    QObject::connect(&video, &DiPlayVideoChannel::protocolError, &app, [&] {
        fail(QStringLiteral("CarPlay video packets failed validation"));
    });
    QObject::connect(&worker, &QProcess::errorOccurred, &app, [&] {
        fail(worker.errorString());
    });
    QObject::connect(&worker, &QProcess::finished, &app, [&](int code, QProcess::ExitStatus status) {
        if (status != QProcess::NormalExit || code != 0) return app.exit(1);
        if (handoff && !videoReceived) return fail(QStringLiteral("CarPlay ended before the first decoded frame"));
        app.exit(0);
    });
    QObject::connect(&startupTimeout, &QTimer::timeout, &app, [&] {
        fail(QStringLiteral("Timed out waiting for the iAP2 check"));
    });
    QString error;
    if (!bluetooth.start(&error)) {
        qCritical("%s", qPrintable(error));
        return 1;
    }
    if (handoff && !startHotspot(hotspot, args, classpath, error)) {
        qCritical("%s", qPrintable(error));
        return 1;
    }
    startupTimeout.start(handoff ? 115000 : verifyAuth ? 60000 : 35000);
    bluetooth.connectPhone(QDBusObjectPath(args.at(3)));
    const int result = app.exec();
    if (worker.state() != QProcess::NotRunning) {
        worker.kill();
        worker.waitForFinished(2000);
    }
    return result;
}
