#pragma once

#include "DiPlayVideo.h"

#include <QLocalServer>
#include <QObject>
#include <QPointer>
#include <QTemporaryDir>
#include <memory>
#include <unordered_map>

class QLocalSocket;

// Receives one DiPlay JVM video stream over a same-user Linux socket.
class DiPlayVideoChannel : public QObject {
    Q_OBJECT

public:
    explicit DiPlayVideoChannel(QObject *parent = nullptr);
    ~DiPlayVideoChannel() override;
    QString listen();
    void stop();
    void setSink(QVideoSink *sink);
    Q_INVOKABLE void attachVideoSink(QObject *sink);
    Q_INVOKABLE void touch(int action, double x, double y);

signals:
    void protocolError();
    void frameDecoded();

private:
    void acceptWorker();
    void readPackets();
    void playAudio(const QByteArray &payload);
    void detach();

    DiPlayVideo m_video;
    QTemporaryDir m_directory;
    QLocalServer m_server;
    QPointer<QLocalSocket> m_socket;
    QMetaObject::Connection m_sinkConnection;
    quint32 m_expected = 0;
    quint8 m_packet = 0;
    bool m_touchDown = false;
    struct AudioOutput;
    std::unordered_map<quint32, std::unique_ptr<AudioOutput>> m_audioOutputs;
};
