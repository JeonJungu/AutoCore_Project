package org.voltaos.diplay

import com.shilapi.xcertplay.airplay.AirPlayConfig
import com.shilapi.xcertplay.airplay.AirPlayDisplayConfig
import com.shilapi.xcertplay.airplay.AirPlaySessionListener
import com.shilapi.xcertplay.iap2.session.Iap2Session
import com.shilapi.xcertplay.mfi.Iap2MfiAuthenticationClient
import com.shilapi.xcertplay.mfi.MfiAuthenticator
import com.shilapi.xcertplay.transport.Iap2IdentificationClient
import com.shilapi.xcertplay.transport.Iap2IdentificationConfig
import com.shilapi.xcertplay.transport.Iap2WirelessCarPlayEndpoint
import com.shilapi.xcertplay.transport.Iap2WirelessControlClient
import com.shilapi.xcertplay.transport.Iap2WirelessIdentification
import com.shilapi.xcertplay.transport.Iap2WirelessSecurity
import java.io.IOException
import java.net.Inet4Address
import java.net.NetworkInterface
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.Path
import java.nio.file.attribute.PosixFilePermission
import java.util.Properties
import java.util.ServiceLoader

/**
 * Accepts an independently provisioned MFi provider on the JVM classpath.
 * The deployment identity contains public device information only.
 */
internal class AccessoryAuthentication private constructor(
    private val identification: Iap2IdentificationConfig,
    private val authenticator: MfiAuthenticator,
) {
    fun verify(session: Iap2Session) {
        Iap2IdentificationClient(session).identify(identification, 10_000)
        Iap2MfiAuthenticationClient(authenticator).run(session, 15_000)
    }

    fun checkSsid(ssid: String) {
        require(identification.wireless?.ssid == ssid)
    }

    fun handoff(session: Iap2Session, wireless: WirelessReceiverSettings, video: VideoMediaSink, pairedDevice: String) {
        val endpoint = wireless.endpoint
        val bluetooth = requireNotNull(identification.wireless)
        checkSsid(endpoint.ssid)
        val config = AirPlayConfig(
            deviceName = identification.name,
            deviceId = endpoint.deviceIdentifier,
            btMac = bluetooth.bluetoothMac,
            sourceVersion = endpoint.sourceVersion,
            main = AirPlayDisplayConfig(wireless.width, wireless.height, fps = 30),
            port = endpoint.airPlayPort,
            manufacturer = identification.manufacturer,
            model = identification.modelIdentifier,
        )
        var receiver: LinuxAirPlayReceiver? = null
        var discovery: LinuxCarPlayDiscovery? = null
        try {
            val result = try {
                Iap2WirelessControlClient(session, Iap2MfiAuthenticationClient(authenticator)).run(
                    identification = identification,
                    endpoint = endpoint,
                    onReady = {
                        println("iPhone accepted the CarPlay accessory identity")
                        val activeReceiver = LinuxAirPlayReceiver(
                            wireless.address, config, wireless.pairing.identity, wireless.pairing.controllers, authenticator,
                            object : AirPlaySessionListener { override val wantsTrace = false }, video,
                        )
                        receiver = activeReceiver
                        discovery = LinuxCarPlayDiscovery(
                            wireless.address, config, wireless.pairing.identity, pairedDevice,
                        ) { activeReceiver.videoPlaying }
                        video.forwardTouches(activeReceiver::touch)
                    },
                    keepAliveAfterDeadline = { receiver?.videoPlaying == true && video.viewerConnected },
                )
            } catch (failure: IOException) {
                if (receiver == null || !session.isClosed) throw failure
                null
            }
            if (result != null) println("Wireless control ended at ${result.stage}")
            val airPlay = receiver ?: throw IOException("No authenticated AirPlay receiver")
            val lifetime = PlaybackLifetime()
            while (lifetime.shouldWait(airPlay.videoPlaying, video.viewerConnected)) Thread.sleep(100)
            if (!video.videoForwarded) throw IOException("No CarPlay video arrived over Wi-Fi")
        } finally {
            try {
                discovery?.close()
            } finally {
                receiver?.close()
            }
        }
    }

    companion object {
        fun load(path: Path): AccessoryAuthentication {
            val providers = ServiceLoader.load(MfiAuthenticator::class.java).iterator()
            val localConfig = path.toAbsolutePath().resolveSibling("software-signer.properties")
            val authenticator = when {
                providers.hasNext() -> providers.next()
                Files.exists(localConfig, LinkOption.NOFOLLOW_LINKS) -> KeyStoreMfiAuthenticator.load(localConfig)
                else -> throw IOException("No provisioned CarPlay authenticator")
            }
            if (providers.hasNext()) throw IOException("Multiple CarPlay authenticators on the classpath")

            val properties = Properties()
            Files.newBufferedReader(path).use { properties.load(it) }
            fun field(name: String): String =
                properties.getProperty(name) ?: throw IOException("Deployment identity is missing $name")
            val identity = Iap2IdentificationConfig(
                name = field("name"),
                modelIdentifier = field("model"),
                manufacturer = field("manufacturer"),
                serialNumber = field("serial"),
                firmwareVersion = field("firmwareVersion"),
                hardwareVersion = field("hardwareVersion"),
                wireless = Iap2WirelessIdentification(field("bluetoothAddress"), field("ssid")),
                externalAccessoryProtocol = "org.voltaos.diplay",
            )
            return AccessoryAuthentication(identity, authenticator)
        }
    }
}

internal data class WirelessReceiverSettings(
    val address: Inet4Address,
    val pairing: AirPlayPairingState,
    val endpoint: Iap2WirelessCarPlayEndpoint,
    val width: Int,
    val height: Int,
)

internal class WirelessDeployment(path: Path) {
    private val properties = readPrivateEndpoint(path)
    private fun field(name: String): String =
        properties.getProperty(name) ?: throw IOException("CarPlay endpoint configuration is missing $name")

    val wifiInterface = field("wifiInterface")
    val ssid = field("ssid")
    val passphrase = field("passphrase")
    val channel = field("channel").toInt()
    private val port = field("airPlayPort").toInt()
    private val deviceIdentifier = field("deviceIdentifier")
    private val sourceVersion = field("sourceVersion")
    private val width = field("width").toInt()
    private val height = field("height").toInt()

    init {
        require(wifiInterface.matches(Regex("[A-Za-z0-9_.-]{1,15}")))
        require(ssid.isNotBlank() && ssid.toByteArray().size <= 32 && !ssid.contains('\u0000'))
        require(passphrase.length in 8..63 && passphrase.all { it in ' '..'~' })
        require(channel in 1..14 || channel in 36..177)
        require(port in 1..65535)
        require(deviceIdentifier.matches(Regex("[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}")))
        require(sourceVersion.isNotBlank() && sourceVersion.all { it in ' '..'~' })
        require(width in 320..1920 && height in 240..1080 && width % 2 == 0 && height % 2 == 0)
    }

    fun endpoint(): WirelessReceiverSettings {
        val iface = NetworkInterface.getByName(wifiInterface)
            ?: throw IOException("CarPlay Wi-Fi interface is unavailable")
        val addresses = iface.inetAddresses.toList().filterIsInstance<Inet4Address>()
            .filterNot { it.isAnyLocalAddress || it.isLoopbackAddress || it.isLinkLocalAddress }
        val configuredAddress = properties.getProperty("listenAddress")
        val address = if (configuredAddress == null) addresses.singleOrNull()
                      else addresses.singleOrNull { it.hostAddress == configuredAddress }
        if (!iface.isUp || address == null)
            throw IOException("CarPlay listen address is unavailable or ambiguous on the Wi-Fi interface")
        val pairing = AirPlayPairingState.open(AirPlayPairingState.defaultDirectory())
        val endpoint = Iap2WirelessCarPlayEndpoint(
            ssid = ssid,
            passphrase = passphrase,
            channel = channel,
            security = Iap2WirelessSecurity.WPA_WPA2,
            ipAddresses = listOf(address.hostAddress),
            airPlayPort = port,
            deviceIdentifier = deviceIdentifier,
            publicKey = pairing.identity.publicKeyHex,
            sourceVersion = sourceVersion,
            accessPointBssid = iface.hardwareAddress,
        )
        return WirelessReceiverSettings(address, pairing, endpoint, width, height)
    }
}

private fun readPrivateEndpoint(path: Path): Properties {
    val privatePermissions = setOf(PosixFilePermission.OWNER_READ, PosixFilePermission.OWNER_WRITE)
    if (!Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS) ||
        !privatePermissions.containsAll(Files.getPosixFilePermissions(path, LinkOption.NOFOLLOW_LINKS)) ||
        Files.size(path) > 8192) {
        throw IOException("CarPlay endpoint configuration must be a private file")
    }
    return Properties().apply { Files.newBufferedReader(path).use { load(it) } }
}
