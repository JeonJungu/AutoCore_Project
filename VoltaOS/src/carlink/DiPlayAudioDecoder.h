#pragma once

#include <QByteArray>
#include <memory>

class DiPlayAudioDecoder {
public:
    enum class Format { Pcm16BigEndian = 1, AacLc = 2, Opus = 3 };

    DiPlayAudioDecoder(Format format, int rate, int channels);
    ~DiPlayAudioDecoder();
    bool matches(Format format, int rate, int channels) const;
    QByteArray decode(const QByteArray &packet);

    static bool supported(Format format, int rate, int channels);

private:
    struct Codec;
    std::unique_ptr<Codec> m_codec;
    Format m_format;
    int m_rate;
    int m_channels;
};
