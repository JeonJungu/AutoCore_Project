#pragma once

#include <QDBusObjectPath>
#include <QString>

// NetworkManager access point for the wireless CarPlay handoff. All calls
// belong on the receiver worker thread because activating Wi-Fi can block.
class DiPlayHotspot {
public:
    DiPlayHotspot() = default;
    ~DiPlayHotspot();
    DiPlayHotspot(const DiPlayHotspot &) = delete;
    DiPlayHotspot &operator=(const DiPlayHotspot &) = delete;

    bool start(const QString &wifiInterface, const QString &ssid, const QString &passphrase, int channel,
               QString *error = nullptr);
    void stop();

private:
    QString m_connectionName;
    QDBusObjectPath m_activeConnection;
};
