#pragma once

#include <QObject>
#include <QProcess>
#include <QStringList>
#include <QUrl>

class QDir;
class QSettings;
class QTcpSocket;

class DiPlayLauncher : public QObject {
    Q_OBJECT
    Q_PROPERTY(bool configured READ configured CONSTANT)
    Q_PROPERTY(bool running READ running NOTIFY runningChanged)
    Q_PROPERTY(bool relayMode READ relayMode CONSTANT)
    Q_PROPERTY(QString errorText READ errorText NOTIFY errorChanged)

public:
    explicit DiPlayLauncher(QObject *parent = nullptr);
    bool configured() const { return !m_program.isEmpty() && !m_arguments.isEmpty(); }
    bool running() const { return m_probe || m_process.state() != QProcess::NotRunning; }
    bool relayMode() const { return m_openXPlay; }
    QString errorText() const { return m_error; }
    Q_INVOKABLE void start();
    Q_INVOKABLE void stop();

signals:
    void runningChanged();
    void errorChanged();

private:
    void configureDiPlay(const QDir &folder, const QSettings &config);
    void probeRelay();
    void finishProbe(bool ready);
    void startProcess();
    void setError(const QString &error);

    QProcess m_process;
    QString m_program;
    QStringList m_arguments;
    QByteArray m_diagnostics;
    QString m_error;
    QUrl m_relayUrl;
    QTcpSocket *m_probe = nullptr;
    bool m_openXPlay = false;
    bool m_stopping = false;
};
