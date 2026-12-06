#include "DiPlayHotspot.h"

#include <QDBusConnection>
#include <QDBusMessage>
#include <QDBusMetaType>
#include <QDBusReply>
#include <QDBusVariant>
#include <QDeadlineTimer>
#include <QThread>
#include <QUuid>
#include <QVariantMap>

using NetworkSettings = QMap<QString, QVariantMap>;
Q_DECLARE_METATYPE(NetworkSettings)

namespace {
const QString nm = QStringLiteral("org.freedesktop.NetworkManager");
const QString nmPath = QStringLiteral("/org/freedesktop/NetworkManager");
const QString activeInterface = QStringLiteral("org.freedesktop.NetworkManager.Connection.Active");
constexpr uint activated = 2;
constexpr uint deactivating = 3;

QDBusMessage managerCall(const QString &method)
{
    return QDBusMessage::createMethodCall(nm, nmPath, nm, method);
}

NetworkSettings hotspotSettings(const QString &wifiInterface, const QByteArray &ssid, const QString &passphrase,
                                int channel)
{
    return {
        {QStringLiteral("connection"), {
            {QStringLiteral("id"), QStringLiteral("AutoCore CarPlay")},
            {QStringLiteral("type"), QStringLiteral("802-11-wireless")},
            {QStringLiteral("interface-name"), wifiInterface},
            {QStringLiteral("autoconnect"), false},
        }},
        {QStringLiteral("802-11-wireless"), {
            {QStringLiteral("ssid"), ssid},
            {QStringLiteral("mode"), QStringLiteral("ap")},
            {QStringLiteral("band"), channel <= 14 ? QStringLiteral("bg") : QStringLiteral("a")},
            {QStringLiteral("channel"), static_cast<uint>(channel)},
        }},
        {QStringLiteral("802-11-wireless-security"), {
            {QStringLiteral("key-mgmt"), QStringLiteral("wpa-psk")},
            {QStringLiteral("proto"), QStringList{QStringLiteral("rsn")}},
            {QStringLiteral("psk"), passphrase},
        }},
        {QStringLiteral("ipv4"), {
            {QStringLiteral("method"), QStringLiteral("shared")},
            {QStringLiteral("never-default"), true},
        }},
        {QStringLiteral("ipv6"), {{QStringLiteral("method"), QStringLiteral("disabled")}}},
    };
}
}

DiPlayHotspot::~DiPlayHotspot()
{
    stop();
}

bool DiPlayHotspot::start(const QString &wifiInterface, const QString &ssid, const QString &passphrase, int channel,
                         QString *error)
{
    if (!m_connectionName.isEmpty()) {
        if (error) *error = QStringLiteral("CarPlay hotspot is already running");
        return false;
    }
    const auto fail = [this, error](const QString &reason) {
        if (error) *error = reason;
        stop();
        return false;
    };
    const auto ssidBytes = ssid.toUtf8();
    if (wifiInterface.isEmpty() || ssidBytes.isEmpty() || ssidBytes.size() > 32 || ssidBytes.contains('\0')
        || passphrase.size() < 8 || passphrase.size() > 63
        || !((channel >= 1 && channel <= 14) || (channel >= 36 && channel <= 177))) {
        return fail(QStringLiteral("Invalid CarPlay hotspot settings"));
    }
    for (QChar character : passphrase) {
        if (character.unicode() < 32 || character.unicode() > 126)
            return fail(QStringLiteral("Invalid CarPlay hotspot passphrase"));
    }
    qDBusRegisterMetaType<NetworkSettings>();
    m_connectionName = QUuid::createUuid().toString(QUuid::WithoutBraces);
    const auto bus = QDBusConnection::connectToBus(QDBusConnection::SystemBus, m_connectionName);
    if (!bus.isConnected()) return fail(QStringLiteral("System D-Bus is unavailable"));

    auto lookup = managerCall(QStringLiteral("GetDeviceByIpIface"));
    lookup << wifiInterface;
    const QDBusReply<QDBusObjectPath> device = bus.call(lookup, QDBus::Block, 3000);
    if (!device.isValid()) return fail(QStringLiteral("NetworkManager cannot locate the Wi-Fi interface"));

    const QVariantMap options{
        {QStringLiteral("persist"), QStringLiteral("volatile")},
        {QStringLiteral("bind-activation"), QStringLiteral("dbus-client")},
    };
    auto activate = managerCall(QStringLiteral("AddAndActivateConnection2"));
    activate << QVariant::fromValue(hotspotSettings(wifiInterface, ssidBytes, passphrase, channel))
             << QVariant::fromValue(device.value()) << QVariant::fromValue(QDBusObjectPath(QStringLiteral("/")))
             << options;
    const auto reply = bus.call(activate, QDBus::Block, 10000);
    if (reply.type() != QDBusMessage::ReplyMessage || reply.arguments().size() != 3)
        return fail(QStringLiteral("NetworkManager rejected the CarPlay hotspot"));
    m_activeConnection = qvariant_cast<QDBusObjectPath>(reply.arguments().at(1));
    if (m_activeConnection.path().isEmpty() || m_activeConnection.path() == QStringLiteral("/"))
        return fail(QStringLiteral("NetworkManager did not return an active connection"));

    auto state = QDBusMessage::createMethodCall(nm, m_activeConnection.path(),
                                               QStringLiteral("org.freedesktop.DBus.Properties"), QStringLiteral("Get"));
    state << activeInterface << QStringLiteral("State");
    QDeadlineTimer deadline(12000);
    while (!deadline.hasExpired()) {
        const QDBusReply<QDBusVariant> status = bus.call(state, QDBus::Block, 1000);
        if (!status.isValid() || status.value().variant().toUInt() >= deactivating)
            return fail(QStringLiteral("CarPlay hotspot activation failed"));
        if (status.value().variant().toUInt() == activated) return true;
        QThread::msleep(100);
    }
    return fail(QStringLiteral("CarPlay hotspot activation timed out"));
}

void DiPlayHotspot::stop()
{
    if (m_connectionName.isEmpty()) return;
    if (!m_activeConnection.path().isEmpty()) {
        auto deactivate = managerCall(QStringLiteral("DeactivateConnection"));
        deactivate << QVariant::fromValue(m_activeConnection);
        QDBusConnection(m_connectionName).call(deactivate, QDBus::Block, 3000);
    }
    QDBusConnection::disconnectFromBus(m_connectionName);
    m_connectionName.clear();
    m_activeConnection = QDBusObjectPath();
}
