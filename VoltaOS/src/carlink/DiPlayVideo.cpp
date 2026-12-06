// SPDX-License-Identifier: GPL-3.0-only
#include "DiPlayVideo.h"

#include <QtEndian>

namespace {
const QByteArray startCode("\0\0\0\1", 4);
const QByteArray shortStartCode("\0\0\1", 3);

// Adapted from DiPlay MediaCodecSupport.kt (GPL-3.0), bf1238ee49dde1f23dd0b8ced1f46893107095f8.
bool appendParameterSets(const QByteArray &record, qsizetype &offset,
                         unsigned count, unsigned type, QByteArray &output)
{
    if (count == 0) return false;
    for (unsigned index = 0; index < count; ++index) {
        if (record.size() - offset < 2) return false;
        const auto size = qFromBigEndian<quint16>(record.constData() + offset);
        offset += 2;
        if (size == 0 || size > record.size() - offset ||
            (static_cast<unsigned char>(record.at(offset)) & 31) != type) return false;
        output.append(startCode);
        output.append(record.constData() + offset, size);
        offset += size;
    }
    return true;
}

bool containsIdr(const QByteArray &frame)
{
    qsizetype offset = 0;
    while ((offset = frame.indexOf(shortStartCode, offset)) >= 0) {
        offset += shortStartCode.size();
        if (offset < frame.size() &&
            (static_cast<unsigned char>(frame.at(offset)) & 31) == 5) return true;
    }
    return false;
}
}

bool DiPlayVideo::configure(const QByteArray &avcConfig)
{
    reset();
    if (avcConfig.size() < 7 || avcConfig.at(0) != 1) return false;

    QByteArray parameterSets;
    qsizetype offset = 6;
    const unsigned spsCount = static_cast<unsigned char>(avcConfig.at(5)) & 31;
    if (!appendParameterSets(avcConfig, offset, spsCount, 7, parameterSets) ||
        offset >= avcConfig.size()) return false;
    const unsigned ppsCount = static_cast<unsigned char>(avcConfig.at(offset++));
    if (!appendParameterSets(avcConfig, offset, ppsCount, 8, parameterSets)) return false;

    m_parameterSets.swap(parameterSets);
    return true;
}

void DiPlayVideo::decode(const QByteArray &annexBFrame)
{
    if (m_parameterSets.isEmpty() ||
        !(annexBFrame.startsWith(startCode) || annexBFrame.startsWith(shortStartCode))) return;

    if (m_waitingForKeyframe) {
        if (!containsIdr(annexBFrame)) return;
        m_decoder.decode(m_parameterSets + annexBFrame);
        m_waitingForKeyframe = m_decoder.frames() == 0;
        return;
    }
    m_decoder.decode(annexBFrame);
}

void DiPlayVideo::reset()
{
    m_decoder.reset();
    m_parameterSets.clear();
    m_waitingForKeyframe = true;
}
