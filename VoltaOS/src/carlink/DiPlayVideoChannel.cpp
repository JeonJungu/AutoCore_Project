#include "DiPlayVideoChannel.h"
#include "CarAudio.h"
#include "DiPlayAudioDecoder.h"

#include <QLocalSocket>
#include <QtEndian>
#include <QVideoFrame>
#include <cmath>

namespace {
constexpr qsizetype HeaderSize = 5;
constexpr quint32 MaxFrame = 8 * 1024 * 1024;
constexpr quint32 MaxConfig = 65535;
constexpr quint8 Reset = 1;
constexpr quint8 Config = 2;
constexpr quint8 Frame = 3;
constexpr quint8 Audio = 4;
constexpr quint8 AudioStop = 5;
constexpr quint32 AudioHeader = 10;
constexpr quint32 MaxAudio = 65536;
constexpr unsigned MaxAudioStreams = 16;
}

struct DiPlayVideoChannel::AudioOutput {
    AudioOutput(DiPlayAudioDecoder::Format format, int rate, int channels)
        : decoder(format, rate, channels), output(rate, channels) {}

    DiPlayAudioDecoder decoder;
    CarAudioOut output;
};

DiPlayVideoChannel::DiPlayVideoChannel(QObject *parent) : QObject(parent)
{
    m_server.setSocketOptions(QLocalServer::UserAccessOption);
    connect(&m_server, &QLocalServer::newConnection, this, &DiPlayVideoChannel::acceptWorker);
}

DiPlayVideoChannel::~DiPlayVideoChannel()
{
    stop();
}

void DiPlayVideoChannel::setSink(QVideoSink *sink)
{
    disconnect(m_sinkConnection);
    m_video.setSink(sink);
    if (sink) {
        m_sinkConnection = connect(sink, &QVideoSink::videoFrameChanged, this, [this](const QVideoFrame &frame) {
            if (frame.isValid()) emit frameDecoded();
        });
    }
}

void DiPlayVideoChannel::attachVideoSink(QObject *sink)
{
    setSink(qobject_cast<QVideoSink *>(sink));
}

void DiPlayVideoChannel::touch(int action, double x, double y)
{
    // The local protocol is one action byte and two unsigned 16-bit coordinates.
    if (!m_socket || action < 0 || action > 2 || !std::isfinite(x) || !std::isfinite(y)) return;
    if ((action == 0 && m_touchDown) || (action != 0 && !m_touchDown)) return;
    if (m_socket->bytesToWrite() >= 4096) {
        if (action == 2) return;
        detach();
        emit protocolError();
        return;
    }
    char packet[5];
    packet[0] = static_cast<char>(action);
    qToBigEndian<quint16>(qRound(qBound(0.0, x, 1.0) * 65535), packet + 1);
    qToBigEndian<quint16>(qRound(qBound(0.0, y, 1.0) * 65535), packet + 3);
    if (m_socket->write(packet, sizeof(packet)) != sizeof(packet)) {
        detach();
        emit protocolError();
        return;
    }
    m_touchDown = action != 1;
}

QString DiPlayVideoChannel::listen()
{
    if (m_server.isListening()) return m_server.fullServerName();
    if (!m_directory.isValid() || !m_server.listen(m_directory.filePath(QStringLiteral("video")))) return {};
    return m_server.fullServerName();
}

void DiPlayVideoChannel::acceptWorker()
{
    while (auto *socket = m_server.nextPendingConnection()) {
        if (m_socket) {
            socket->abort();
            socket->deleteLater();
            continue;
        }
        m_socket = socket;
        socket->setReadBufferSize(MaxFrame + HeaderSize);
        connect(socket, &QLocalSocket::readyRead, this, &DiPlayVideoChannel::readPackets);
        connect(socket, &QLocalSocket::disconnected, this, &DiPlayVideoChannel::detach);
        readPackets();
    }
}

void DiPlayVideoChannel::readPackets()
{
    while (m_socket) {
        if (m_packet == 0) {
            if (m_socket->bytesAvailable() < HeaderSize) return;
            const QByteArray header = m_socket->read(HeaderSize);
            m_packet = static_cast<quint8>(header.at(0));
            m_expected = qFromBigEndian<quint32>(header.constData() + 1);
            const bool valid = (m_packet == Reset && m_expected == 0)
                || (m_packet == Config && m_expected > 0 && m_expected <= MaxConfig)
                || (m_packet == Frame && m_expected > 0 && m_expected <= MaxFrame)
                || (m_packet == Audio && m_expected > AudioHeader && m_expected <= MaxAudio + AudioHeader)
                || (m_packet == AudioStop && m_expected == 4);
            if (!valid) {
                detach();
                emit protocolError();
                return;
            }
        }
        if (m_socket->bytesAvailable() < m_expected) return;
        const QByteArray payload = m_socket->read(m_expected);
        const auto packet = m_packet;
        m_packet = 0;
        m_expected = 0;
        if (packet == Reset) m_video.reset();
        if (packet == Config && !m_video.configure(payload)) {
            detach();
            emit protocolError();
            return;
        }
        if (packet == Frame) m_video.decode(payload);
        if (packet == Audio) playAudio(payload);
        if (packet == AudioStop) m_audioOutputs.erase(qFromBigEndian<quint32>(payload.constData()));
    }
}

void DiPlayVideoChannel::playAudio(const QByteArray &payload)
{
    const auto id = qFromBigEndian<quint32>(payload.constData());
    const auto format = static_cast<DiPlayAudioDecoder::Format>(payload.at(4));
    const int channels = static_cast<quint8>(payload.at(5));
    const auto rate = qFromBigEndian<quint32>(payload.constData() + 6);
    if (id == 0 || id > MaxAudioStreams || rate > 48000 ||
        !DiPlayAudioDecoder::supported(format, static_cast<int>(rate), channels)) return;
    auto &stream = m_audioOutputs[id];
    if (!stream || !stream->decoder.matches(format, rate, channels))
        stream = std::make_unique<AudioOutput>(format, rate, channels);
    const auto pcm = stream->decoder.decode(payload.mid(AudioHeader));
    if (!pcm.isEmpty()) stream->output.push(pcm);
}

void DiPlayVideoChannel::detach()
{
    if (auto *socket = m_socket.data()) {
        m_socket.clear();
        socket->disconnect(this);
        socket->abort();
        socket->deleteLater();
    }
    m_packet = 0;
    m_expected = 0;
    m_touchDown = false;
    m_video.reset();
    m_audioOutputs.clear();
}

void DiPlayVideoChannel::stop()
{
    m_server.close();
    detach();
}
