package org.voltaos.diplay

import com.shilapi.xcertplay.airplay.AirPlayConfig
import com.shilapi.xcertplay.airplay.AirPlayContact
import com.shilapi.xcertplay.airplay.AirPlayIdentity
import com.shilapi.xcertplay.airplay.AirPlaySession
import com.shilapi.xcertplay.airplay.AirPlaySessionListener
import com.shilapi.xcertplay.airplay.CarPlayMediaEngine
import com.shilapi.xcertplay.airplay.MediaSink
import com.shilapi.xcertplay.airplay.PairingStore
import com.shilapi.xcertplay.mfi.MfiAuthenticator
import java.io.Closeable
import java.io.IOException
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket

/** Receives one iPhone control connection on the explicit CarPlay interface address. */
internal class LinuxAirPlayReceiver(
    address: InetAddress,
    private val config: AirPlayConfig,
    private val identity: AirPlayIdentity,
    private val pairings: PairingStore,
    private val authenticator: MfiAuthenticator,
    private val listener: AirPlaySessionListener,
    private val mediaSink: MediaSink,
) : Closeable {
    private val server = ServerSocket()
    private val lock = Any()
    private var current: AirPlaySession? = null
    private var closed = false

    val port: Int get() = server.localPort
    val videoPlaying: Boolean get() = synchronized(lock) { current?.hasReceivedMainVideo == true }

    fun touch(contacts: List<AirPlayContact>) {
        val session = synchronized(lock) { current }
        if (session?.hasReceivedMainVideo == true) session.sendTouch(contacts)
    }

    init {
        try {
            require(!address.isAnyLocalAddress) { "An explicit CarPlay listen address is required" }
            server.bind(InetSocketAddress(address, config.port), 1)
        } catch (failure: Exception) {
            server.close()
            throw failure
        }
        Thread(::accept, "volta-carplay-airplay").apply { isDaemon = true; start() }
    }

    private fun accept() {
        try {
            while (!server.isClosed) {
                val socket = server.accept()
                synchronized(lock) {
                    if (closed || current?.isClosed == false) {
                        socket.close()
                    } else {
                        try {
                            val session = AirPlaySession(
                                socket, config, identity, pairings, authenticator,
                                listener, CarPlayMediaEngine(mediaSink),
                            )
                            current = session
                            session.start()
                        } catch (failure: Exception) {
                            socket.close()
                            listener.onTransportError("Cannot open AirPlay control connection")
                        }
                    }
                }
            }
        } catch (_: IOException) {
            if (!server.isClosed) listener.onTransportError("AirPlay listener stopped unexpectedly")
        }
    }

    override fun close() {
        val session = synchronized(lock) {
            closed = true
            current.also { current = null }
        }
        try {
            server.close()
        } finally {
            session?.close()
        }
    }
}
