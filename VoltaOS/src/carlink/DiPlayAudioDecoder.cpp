#include "DiPlayAudioDecoder.h"

#include <QtEndian>
#include <algorithm>
#include <cstring>
#include <iterator>

extern "C" {
#include <libavcodec/avcodec.h>
#include <libswresample/swresample.h>
}

namespace {
constexpr int Frequencies[]{96000, 88200, 64000, 48000, 44100, 32000, 24000,
                            22050, 16000, 12000, 11025, 8000, 7350};

QByteArray codecConfig(DiPlayAudioDecoder::Format format, int rate, int channels)
{
    if (format == DiPlayAudioDecoder::Format::AacLc) {
        const auto index = std::find(std::begin(Frequencies), std::end(Frequencies), rate) - std::begin(Frequencies);
        QByteArray bytes(2, '\0');
        qToBigEndian<quint16>((2 << 11) | (index << 7) | (channels << 3), bytes.data());
        return bytes;
    }
    if (format == DiPlayAudioDecoder::Format::Opus) {
        QByteArray bytes("OpusHead");
        bytes.resize(19, '\0');
        bytes[8] = 1;
        bytes[9] = static_cast<char>(channels);
        qToLittleEndian<quint32>(rate, bytes.data() + 12);
        return bytes;
    }
    return {};
}
}

struct DiPlayAudioDecoder::Codec {
    AVCodecContext *context = nullptr;
    AVPacket *packet = nullptr;
    AVFrame *decoded = nullptr;
    AVFrame *output = nullptr;
    SwrContext *resampler = nullptr;

    ~Codec()
    {
        swr_free(&resampler);
        av_frame_free(&output);
        av_frame_free(&decoded);
        av_packet_free(&packet);
        avcodec_free_context(&context);
    }
};

DiPlayAudioDecoder::DiPlayAudioDecoder(Format format, int rate, int channels)
    : m_format(format), m_rate(rate), m_channels(channels)
{
    if (!supported(format, rate, channels) || format == Format::Pcm16BigEndian) return;
    const auto *decoder = avcodec_find_decoder(format == Format::AacLc ? AV_CODEC_ID_AAC : AV_CODEC_ID_OPUS);
    if (!decoder) return;
    auto codec = std::make_unique<Codec>();
    codec->context = avcodec_alloc_context3(decoder);
    if (!codec->context) return;
    const auto config = codecConfig(format, rate, channels);
    codec->context->sample_rate = rate;
    av_channel_layout_default(&codec->context->ch_layout, channels);
    codec->context->extradata = static_cast<uint8_t *>(av_mallocz(config.size() + AV_INPUT_BUFFER_PADDING_SIZE));
    if (!codec->context->extradata) return;
    std::memcpy(codec->context->extradata, config.constData(), config.size());
    codec->context->extradata_size = static_cast<int>(config.size());
    if (avcodec_open2(codec->context, decoder, nullptr) < 0) return;
    codec->packet = av_packet_alloc();
    codec->decoded = av_frame_alloc();
    codec->output = av_frame_alloc();
    codec->resampler = swr_alloc();
    if (codec->packet && codec->decoded && codec->output && codec->resampler) m_codec = std::move(codec);
}

DiPlayAudioDecoder::~DiPlayAudioDecoder() = default;

bool DiPlayAudioDecoder::supported(Format format, int rate, int channels)
{
    if (channels < 1 || channels > 2 || rate < 8000 || rate > 48000) return false;
    if (format == Format::AacLc)
        return std::find(std::begin(Frequencies), std::end(Frequencies), rate) != std::end(Frequencies);
    return format == Format::Pcm16BigEndian || format == Format::Opus;
}

bool DiPlayAudioDecoder::matches(Format format, int rate, int channels) const
{
    return m_format == format && m_rate == rate && m_channels == channels;
}

QByteArray DiPlayAudioDecoder::decode(const QByteArray &packet)
{
    if (packet.isEmpty() || packet.size() > 65536) return {};
    if (m_format == Format::Pcm16BigEndian) {
        if (!supported(m_format, m_rate, m_channels) || packet.size() % (2 * m_channels) != 0) return {};
        QByteArray pcm(packet.size(), Qt::Uninitialized);
        for (qsizetype offset = 0; offset < packet.size(); offset += 2)
            qToLittleEndian(qFromBigEndian<quint16>(packet.constData() + offset), pcm.data() + offset);
        return pcm;
    }
    if (!m_codec) return {};
    auto &codec = *m_codec;
    if (av_new_packet(codec.packet, static_cast<int>(packet.size())) < 0) return {};
    std::memcpy(codec.packet->data, packet.constData(), packet.size());
    const auto sent = avcodec_send_packet(codec.context, codec.packet);
    av_packet_unref(codec.packet);
    if (sent < 0) return {};

    QByteArray pcm;
    while (avcodec_receive_frame(codec.context, codec.decoded) == 0) {
        auto *output = codec.output;
        output->format = AV_SAMPLE_FMT_S16;
        output->sample_rate = m_rate;
        av_channel_layout_default(&output->ch_layout, m_channels);
        if (swr_convert_frame(codec.resampler, output, codec.decoded) == 0 && output->data[0])
            pcm.append(reinterpret_cast<const char *>(output->data[0]), output->nb_samples * m_channels * 2);
        av_frame_unref(output);
        av_frame_unref(codec.decoded);
    }
    return pcm;
}
