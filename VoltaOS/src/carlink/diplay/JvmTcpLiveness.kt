package com.shilapi.xcertplay.network

import java.io.IOException
import java.net.Socket
import java.net.SocketOption

internal object TcpLiveness {
    fun configure(socket: Socket, diagnostic: (String) -> Unit) {
        socket.keepAlive = true
        val values = mapOf("TCP_KEEPIDLE" to 10, "TCP_KEEPINTERVAL" to 3, "TCP_KEEPCOUNT" to 3)
        try {
            for (option in socket.supportedOptions()) {
                val value = values[option.name()] ?: continue
                if (option.type() != Int::class.javaObjectType) continue
                @Suppress("UNCHECKED_CAST")
                socket.setOption(option as SocketOption<Int>, value)
            }
        } catch (_: IOException) {
            diagnostic("JVM TCP keepalive tuning unavailable")
        } catch (_: UnsupportedOperationException) {
            diagnostic("JVM TCP keepalive tuning unavailable")
        }
    }
}
