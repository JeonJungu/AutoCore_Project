package org.voltaos.diplay

import java.util.concurrent.TimeUnit

/** After iAP2 ends, allow the Wi-Fi stream to arrive or replace a dropped connection. */
internal class PlaybackLifetime(
    private val clock: () -> Long = System::nanoTime,
    private val initialWaitNanos: Long = TimeUnit.SECONDS.toNanos(15),
    private val reconnectWaitNanos: Long = TimeUnit.SECONDS.toNanos(10),
) {
    private val started = clock()
    private var lastVideo: Long? = null

    fun shouldWait(videoPlaying: Boolean, viewerConnected: Boolean): Boolean {
        if (!viewerConnected) return false
        val now = clock()
        if (videoPlaying) lastVideo = now
        return lastVideo?.let { now - it < reconnectWaitNanos } ?: (now - started < initialWaitNanos)
    }
}
