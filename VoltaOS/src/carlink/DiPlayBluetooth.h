#pragma once

#include <QDBusConnection>
#include <QDBusObjectPath>
#include <QDBusUnixFileDescriptor>
#include <QObject>
#include <QVariantMap>

// DiPlay's outbound RFCOMM transport for a paired iPhone on Linux.
class DiPlayBlueZProfile;

class DiPlayBluetooth : public QObject {
    Q_OBJECT

public:
    explicit DiPlayBluetooth(QObject *parent = nullptr);
    ~DiPlayBluetooth() override;

    bool start(QString *error = nullptr);
    void connectPhone(const QDBusObjectPath &device);
    void stop();

signals:
    // The descriptor is borrowed until disconnected(); duplicate it if it has to outlive the slot.
    void connected(int descriptor);
    void disconnected();
    void connectionFailed(const QString &reason);

private:
    friend class DiPlayBlueZProfile;
    void releaseProfile();
    bool takeConnection(const QString &device, const QDBusUnixFileDescriptor &socket);
    void closeSocket();

    QDBusConnection m_bus;
    QString m_bluezOwner;
    QString m_device;
    QDBusUnixFileDescriptor m_socket;
    DiPlayBlueZProfile *m_profile;
    bool m_registered = false;
    bool m_exported = false;
    quint64 m_attempt = 0;
};
