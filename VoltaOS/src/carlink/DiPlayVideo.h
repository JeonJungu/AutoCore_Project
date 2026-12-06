#pragma once

#include "CarVideoDecoder.h"

// Linux output for DiPlay's H.264 MediaSink callbacks. Configure, decode and
// reset must run on the same thread. The sink may be set from the UI thread.
class DiPlayVideo {
public:
    void setSink(QVideoSink *sink) { m_decoder.setSink(sink); }
    bool configure(const QByteArray &avcConfig);
    void decode(const QByteArray &annexBFrame);
    void reset();

private:
    CarVideoDecoder m_decoder;
    QByteArray m_parameterSets;
    bool m_waitingForKeyframe = true;
};
