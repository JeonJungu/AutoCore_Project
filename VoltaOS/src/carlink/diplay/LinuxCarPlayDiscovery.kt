package org.voltaos.diplay

import com.shilapi.xcertplay.airplay.AirPlayConfig
import com.shilapi.xcertplay.airplay.AirPlayIdentity
import com.shilapi.xcertplay.airplay.AirPlayInfoPlist
import java.io.Closeable
import java.io.IOException
import java.net.Inet4Address
import java.net.InetSocketAddress
import java.net.NetworkInterface
import java.net.Socket
import java.nio.ByteBuffer
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.TimeUnit
import javax.jmdns.JmDNS
import javax.jmdns.ServiceEvent
import javax.jmdns.ServiceInfo
import javax.jmdns.ServiceListener

/** Advertises AirPlay on the CarPlay AP and contacts only the Bluetooth-paired iPhone. */
internal class LinuxCarPlayDiscovery(
    private val address: Inet4Address,
    private val config: AirPlayConfig,
    private val identity: AirPlayIdentity,
    pairedDevice: String,
    private val videoPlaying: () -> Boolean,
) : Closeable {
    private val peerId = normalizeMac(pairedDevice)
    private val candidates = ArrayBlockingQueue<InetSocketAddress>(4)
    private val prefix = NetworkInterface.getByInetAddress(address)?.interfaceAddresses
        ?.firstOrNull { it.address == address }?.networkPrefixLength?.toInt() ?: 0
    @Volatile private var closed = false
    private val mdns: JmDNS
    private val worker: Thread

    init {
        require(peerId.matches(Regex("[0-9a-f]{12}")))
        require(prefix in 1..32) { "CarPlay mDNS requires an interface prefix" }
        val hostname = "carplay-${normalizeMac(config.deviceId)}"
        mdns = JmDNS.create(address, hostname)
        try {
            mdns.registerService(ServiceInfo.create(AIRPLAY, config.deviceName, config.port, 0, 0,
                airPlayTxtRecords(config, identity)))
            mdns.addServiceListener(CONTROL, object : ServiceListener {
                override fun serviceAdded(event: ServiceEvent) {
                    if (!closed) event.dns.requestServiceInfo(event.type, event.name, true, 0)
                }

                override fun serviceRemoved(event: ServiceEvent) = Unit

                override fun serviceResolved(event: ServiceEvent) {
                    val info = event.info
                    if (closed || !matchesPhone(info.getPropertyString("id"), peerId) || info.port !in 1..65535)
                        return
                    for (remote in info.inet4Addresses) {
                        if (sameNetwork(address, remote, prefix)) candidates.offer(InetSocketAddress(remote, info.port))
                    }
                }
            })
        } catch (failure: Exception) {
            mdns.close()
            throw failure
        }
        worker = Thread(::probe, "volta-carplay-mdns").apply { isDaemon = true; start() }
    }

    private fun probe() {
        try {
            while (!closed && !videoPlaying()) {
                val peer = candidates.poll(500, TimeUnit.MILLISECONDS) ?: continue
                repeat(4) {
                    if (closed || videoPlaying() || connect(peer)) return
                    Thread.sleep(1000)
                }
            }
        } catch (_: InterruptedException) {
            Thread.currentThread().interrupt()
        }
    }

    private fun connect(peer: InetSocketAddress): Boolean = try {
        Socket().use { socket ->
            socket.bind(InetSocketAddress(address, 0))
            socket.connect(peer, 2500)
            socket.soTimeout = 2500
            val version = config.sourceVersion
            require('\r' !in version && '\n' !in version)
            val request = "GET /ctrl-int/1/connect HTTP/1.1\r\n" +
                "Host: ${peer.address.hostAddress}:${peer.port}\r\nUser-Agent: AirPlay/$version\r\n" +
                "AirPlay-Receiver-Device-ID: ${normalizeMac(config.deviceId)}\r\nConnection: close\r\n\r\n"
            socket.getOutputStream().apply { write(request.toByteArray(Charsets.US_ASCII)); flush() }
            val response = socket.getInputStream().buffered()
            val line = StringBuilder()
            repeat(1024) {
                val next = response.read()
                if (next < 0 || next == '\n'.code) return@use line.startsWith("HTTP/1.0 2") || line.startsWith("HTTP/1.1 2")
                line.append(next.toChar())
            }
            false
        }
    } catch (_: IOException) {
        false
    }

    override fun close() {
        closed = true
        worker.interrupt()
        mdns.close()
    }

    internal companion object {
        private const val AIRPLAY = "_airplay._tcp.local."
        private const val CONTROL = "_carplay-ctrl._tcp.local."

        private fun normalizeMac(value: String) = value.replace(":", "").replace("-", "").lowercase()

        fun matchesPhone(advertisedId: String?, pairedId: String) =
            advertisedId != null && normalizeMac(advertisedId) == normalizeMac(pairedId)

        fun sameNetwork(local: Inet4Address, peer: Inet4Address, prefix: Int): Boolean {
            if (prefix !in 1..32 || peer == local || peer.isAnyLocalAddress || peer.isMulticastAddress) return false
            val mask = -1 shl (32 - prefix)
            return (ByteBuffer.wrap(local.address).int and mask) == (ByteBuffer.wrap(peer.address).int and mask)
        }

        // Same public TXT record as DiPlay's CarPlayBonjourProtocol.
        fun airPlayTxtRecords(config: AirPlayConfig, identity: AirPlayIdentity): Map<String, String> {
            val features = AirPlayInfoPlist.features(config)
            val low = "0x${(features and 0xffffffffL).toString(16)}"
            val high = features ushr 32
            return linkedMapOf(
                "deviceid" to config.deviceId,
                "features" to if (high == 0L) low else "$low,0x${high.toString(16)}",
                "flags" to "0x4",
                "model" to config.model,
                "srcvers" to config.sourceVersion,
                "protovers" to "1.1",
                "pi" to identity.pairingId,
                "pk" to identity.publicKeyHex,
            )
        }
    }
}
