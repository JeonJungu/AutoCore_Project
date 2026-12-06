#pragma once

#include <QByteArray>
#include <QObject>
#include <QTemporaryDir>

class QSocketNotifier;

// One private Unix socket, relaying an existing, paired RFCOMM connection.
class SocketRelay : public QObject {
    Q_OBJECT

public:
    ~SocketRelay() override;
    QString start(int bluetoothSocket);
    void stop();

signals:
    void failed();

private:
    struct Direction {
        int source = -1;
        int destination = -1;
        QSocketNotifier *reader = nullptr;
        QSocketNotifier *writer = nullptr;
        QByteArray pending;
        bool eof = false;
    };

    void acceptWorker();
    void startDirection(Direction &direction, int source, int destination);
    void read(Direction &direction);
    void write(Direction &direction);
    void fail();

    QTemporaryDir m_directory;
    QSocketNotifier *m_listener = nullptr;
    int m_server = -1;
    int m_bluetooth = -1;
    int m_worker = -1;
    Direction m_toWorker;
    Direction m_toPhone;
};
