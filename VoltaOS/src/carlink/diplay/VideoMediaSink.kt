package org.voltaos.diplay

import com.shilapi.xcertplay.airplay.AirPlayContact
import com.shilapi.xcertplay.airplay.AudioCodecKind
import com.shilapi.xcertplay.airplay.AudioFormat
import com.shilapi.xcertplay.airplay.AudioStreamId
import com.shilapi.xcertplay.airplay.MediaSink
import com.shilapi.xcertplay.airplay.VideoCodec
import java.io.Closeable
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.channels.ClosedSelectorException
import java.nio.file.Path

/** Main-display video and touch on the same-user VoltaOS socket. */
internal class VideoMediaSink(path: Path) : MediaSink, Closeable {
    private val stream = LinuxIap2Stream.connect(path)
    @Volatile private var attached = true
    private var avc = false
    private val audioStreams = mutableMapOf<AudioStreamId, Int>()
    @Volatile var videoForwarded = false
        private set
    val viewerConnected: Boolean get() = attached

    @Synchronized override fun onVideoCodec(type: Int, codec: VideoCodec) {
        if (type != MAIN_SCREEN) return
        avc = codec == VideoCodec.H264
        transmit(RESET, EMPTY)
    }

    @Synchronized override fun onVideoConfig(type: Int, codecData: ByteArray) {
        if (type == MAIN_SCREEN && avc && codecData.size in 1..MAX_CONFIG) transmit(CONFIG, codecData)
    }

    @Synchronized override fun onVideoFrame(type: Int, naluBytes: ByteArray) {
        if (type == MAIN_SCREEN && avc && naluBytes.size in 1..MAX_FRAME && transmit(FRAME, naluBytes))
            videoForwarded = true
    }

    @Synchronized override fun onScreenStreamActive(type: Int, active: Boolean) {
        if (type != MAIN_SCREEN || active) return
        avc = false
        transmit(RESET, EMPTY)
    }

    override fun hasVideoOutput(type: Int): Boolean = type == MAIN_SCREEN && attached

    @Synchronized override fun onAudioRtp(id: AudioStreamId, format: AudioFormat, rtp: ByteArray, sample: Int) {
        if (!attached || rtp.size !in (RTP_HEADER + 1)..(RTP_HEADER + MAX_AUDIO) ||
            format.channels !in 1..2 || format.sampleRate !in 8000..48000) return
        val streamId = audioStreams[id] ?: (1..MAX_AUDIO_STREAMS)
            .firstOrNull { it !in audioStreams.values }?.also { audioStreams[id] = it } ?: return
        val kind = when (format.codec) {
            AudioCodecKind.LPCM -> 1
            AudioCodecKind.AAC_LC -> 2
            AudioCodecKind.OPUS -> 3
        }
        val payload = ByteBuffer.allocate(10 + rtp.size - RTP_HEADER)
            .putInt(streamId).put(kind.toByte()).put(format.channels.toByte()).putInt(format.sampleRate)
            .put(rtp, RTP_HEADER, rtp.size - RTP_HEADER).array()
        transmit(AUDIO, payload)
    }

    @Synchronized override fun onAudioStopped(id: AudioStreamId) {
        val streamId = audioStreams.remove(id) ?: return
        transmit(AUDIO_STOP, ByteBuffer.allocate(4).putInt(streamId).array())
    }

    fun forwardTouches(onTouch: (List<AirPlayContact>) -> Unit) {
        Thread({
            val packet = ByteBuffer.allocate(5)
            var pressed = false
            try {
                while (attached) {
                    val bytes = stream.recv(packet.remaining(), 1000) ?: continue
                    if (bytes.isEmpty()) break
                    packet.put(bytes)
                    if (packet.hasRemaining()) continue
                    packet.flip()
                    val action = packet.get().toInt()
                    val x = (packet.short.toInt() and 0xffff) / 65535.0
                    val y = (packet.short.toInt() and 0xffff) / 65535.0
                    packet.clear()
                    if (action !in 0..2) break
                    if ((action == 0 && pressed) || (action != 0 && !pressed)) continue
                    pressed = action != 1
                    onTouch(listOf(AirPlayContact(0, x, y, pressed)))
                }
            } catch (_: IOException) {
                // The local viewer exited.
            } catch (_: ClosedSelectorException) {
                // The CarPlay session closed while this worker waited for input.
            } finally {
                try {
                    if (pressed) onTouch(emptyList())
                } finally {
                    close()
                }
            }
        }, "volta-carplay-touch").apply { isDaemon = true; start() }
    }

    override fun close() {
        attached = false
        stream.close()
    }

    private fun transmit(kind: Byte, payload: ByteArray): Boolean {
        if (!attached) return false
        return try {
            stream.send(ByteBuffer.allocate(5).put(kind).putInt(payload.size).array())
            if (payload.isNotEmpty()) stream.send(payload)
            true
        } catch (_: IOException) {
            close()
            false
        } catch (_: ClosedSelectorException) {
            close()
            false
        }
    }

    private companion object {
        const val MAIN_SCREEN = 110
        const val MAX_CONFIG = 65535
        const val MAX_FRAME = 8 * 1024 * 1024
        const val RESET: Byte = 1
        const val CONFIG: Byte = 2
        const val FRAME: Byte = 3
        const val AUDIO: Byte = 4
        const val AUDIO_STOP: Byte = 5
        const val RTP_HEADER = 12
        const val MAX_AUDIO = 65536
        const val MAX_AUDIO_STREAMS = 16
        val EMPTY = ByteArray(0)
    }
}
