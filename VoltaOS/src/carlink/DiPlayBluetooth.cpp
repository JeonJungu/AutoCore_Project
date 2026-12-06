#include "DiPlayBluetooth.h"

#include <QDBusConnectionInterface>
#include <QDBusMessage>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QDBusServiceWatcher>
#include <QDBusVirtualObject>

#include <sys/socket.h>

namespace {
const QString bluez = QStringLiteral("org.bluez");
const QString profilePath = QStringLiteral("/org/voltaos/DiPlayBluetooth");
const QString profileManager = QStringLiteral("org.bluez.ProfileManager1");
const QString deviceInterface = QStringLiteral("org.bluez.Device1");
// Same phone service used by DiPlay's createRfcommSocketToServiceRecord.
const QString iphoneService = QStringLiteral("00000000-deca-fade-deca-deafdecacafe");
}

class DiPlayBlueZProfile final : public QDBusVirtualObject {
public:
    explicit DiPlayBlueZProfile(DiPlayBluetooth *owner) : QDBusVirtualObject(owner), m_owner(owner) {}

    QString introspect(const QString &) const override
    {
        return QStringLiteral(
            "<interface name=\"org.bluez.Profile1\">"
            "<method name=\"Release\"><annotation name=\"org.freedesktop.DBus.Method.NoReply\" value=\"true\"/></method>"
            "<method name=\"NewConnection\"><arg type=\"o\" direction=\"in\"/><arg type=\"h\" direction=\"in\"/>"
            "<arg type=\"a{sv}\" direction=\"in\"/></method>"
            "<method name=\"RequestDisconnection\"><arg type=\"o\" direction=\"in\"/></method>"
            "</interface>");
    }

    bool handleMessage(const QDBusMessage &message, const QDBusConnection &connection) override
    {
        if (message.interface() != QStringLiteral("org.bluez.Profile1")) return false;
        if (message.service() != m_owner->m_bluezOwner) {
            connection.send(message.createErrorReply(QStringLiteral("org.freedesktop.DBus.Error.AccessDenied"),
                                                     QStringLiteral("BlueZ owns this profile")));
            return true;
        }

        const auto values = message.arguments();
        const QString method = message.member();
        const QString signature = message.signature();
        if (method == QStringLiteral("Release") && signature.isEmpty()) {
            m_owner->releaseProfile();
        } else if (method == QStringLiteral("NewConnection") && signature == QStringLiteral("oha{sv}")) {
            const auto device = qvariant_cast<QDBusObjectPath>(values.at(0)).path();
            const auto socket = qvariant_cast<QDBusUnixFileDescriptor>(values.at(1));
            if (!m_owner->takeConnection(device, socket)) {
                connection.send(message.createErrorReply(QStringLiteral("org.bluez.Error.Rejected"),
                                                         QStringLiteral("Unexpected RFCOMM connection")));
                return true;
            }
        } else if (method == QStringLiteral("RequestDisconnection") && signature == QStringLiteral("o")) {
            const auto device = qvariant_cast<QDBusObjectPath>(values.at(0)).path();
            if (device == m_owner->m_device) m_owner->closeSocket();
        } else {
            return false;
        }
        if (message.isReplyRequired()) connection.send(message.createReply());
        return true;
    }

private:
    DiPlayBluetooth *m_owner;
};

DiPlayBluetooth::DiPlayBluetooth(QObject *parent)
    : QObject(parent), m_bus(QDBusConnection::systemBus()), m_profile(new DiPlayBlueZProfile(this))
{
    auto *watcher = new QDBusServiceWatcher(bluez, m_bus, QDBusServiceWatcher::WatchForOwnerChange, this);
    connect(watcher, &QDBusServiceWatcher::serviceOwnerChanged, this,
            [this](const QString &, const QString &previous, const QString &) {
        if (m_registered && m_bluezOwner == previous) releaseProfile();
    });
}

DiPlayBluetooth::~DiPlayBluetooth()
{
    stop();
}

bool DiPlayBluetooth::start(QString *error)
{
    if (m_registered) return true;
    if (!m_bus.isConnected()) {
        if (error) *error = QStringLiteral("System D-Bus is unavailable");
        return false;
    }
    const auto owner = m_bus.interface()->serviceOwner(bluez);
    if (!owner.isValid() || owner.value().isEmpty()) {
        if (error) *error = QStringLiteral("BlueZ is unavailable");
        return false;
    }
    if (!m_exported)
        m_exported = m_bus.registerVirtualObject(profilePath, m_profile);
    if (!m_exported) {
        if (error) *error = m_bus.lastError().message();
        return false;
    }
    m_bluezOwner = owner.value();
    const QVariantMap options{
        {QStringLiteral("Role"), QStringLiteral("client")},
        {QStringLiteral("RequireAuthentication"), true}
    };
    auto request = QDBusMessage::createMethodCall(m_bluezOwner, QStringLiteral("/org/bluez"),
                                                profileManager, QStringLiteral("RegisterProfile"));
    request << QVariant::fromValue(QDBusObjectPath(profilePath)) << iphoneService << options;
    const auto reply = m_bus.call(request, QDBus::Block, 3000);
    m_registered = reply.type() == QDBusMessage::ReplyMessage;
    if (!m_registered) {
        if (error) *error = reply.errorMessage();
        stop();
    }
    return m_registered;
}

void DiPlayBluetooth::connectPhone(const QDBusObjectPath &device)
{
    if (!m_registered || !m_device.isEmpty()) {
        emit connectionFailed(QStringLiteral("Bluetooth profile is unavailable or busy"));
        return;
    }
    m_device = device.path();
    const auto attempt = ++m_attempt;
    auto request = QDBusMessage::createMethodCall(m_bluezOwner, m_device, deviceInterface,
                                                QStringLiteral("ConnectProfile"));
    request << iphoneService;
    auto *watcher = new QDBusPendingCallWatcher(m_bus.asyncCall(request, 20000), this);
    connect(watcher, &QDBusPendingCallWatcher::finished, this, [this, attempt](QDBusPendingCallWatcher *call) {
        const QDBusPendingReply<> reply = *call;
        call->deleteLater();
        if (attempt != m_attempt || m_socket.isValid()) return;
        if (reply.isError()) {
            closeSocket();
            emit connectionFailed(reply.error().message());
        }
    });
}

void DiPlayBluetooth::stop()
{
    const bool registered = m_registered;
    m_registered = false;
    if (registered) {
        auto request = QDBusMessage::createMethodCall(m_bluezOwner, QStringLiteral("/org/bluez"),
                                                    profileManager, QStringLiteral("UnregisterProfile"));
        request << QVariant::fromValue(QDBusObjectPath(profilePath));
        m_bus.call(request, QDBus::Block, 3000);
    }
    if (m_exported) {
        m_bus.unregisterObject(profilePath);
        m_exported = false;
    }
    m_bluezOwner.clear();
    closeSocket();
}

void DiPlayBluetooth::releaseProfile()
{
    m_registered = false;
    m_bluezOwner.clear();
    closeSocket();
}

bool DiPlayBluetooth::takeConnection(const QString &device, const QDBusUnixFileDescriptor &socket)
{
    if (!m_registered || device != m_device || m_socket.isValid() || !socket.isValid()) return false;
    m_socket = socket;
    emit connected(m_socket.fileDescriptor());
    return true;
}

void DiPlayBluetooth::closeSocket()
{
    ++m_attempt;
    m_device.clear();
    if (!m_socket.isValid()) return;
    ::shutdown(m_socket.fileDescriptor(), SHUT_RDWR);
    m_socket = {};
    emit disconnected();
}
