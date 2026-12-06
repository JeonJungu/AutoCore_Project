package org.voltaos.diplay

import com.shilapi.xcertplay.iap2.session.Iap2Session
import com.shilapi.xcertplay.mfi.MfiException
import java.io.DataOutputStream
import java.io.IOException
import java.nio.file.Path
import java.security.GeneralSecurityException
import java.util.ServiceConfigurationError
import kotlin.system.exitProcess

/** Checks the Linux link, optionally verifying an independently provisioned accessory identity. */
fun main(args: Array<String>) {
    val verifyAuth = args.size == 3 && args[1] == "--verify-auth"
    val handoff = args.size == 6 && args[1] == "--handoff"
    val preflight = args.size == 3 && args[0] == "--hotspot-preflight"
    if (args.size != 1 && !verifyAuth && !handoff && !preflight) {
        System.err.println("Usage: Iap2LinkCheckKt <local-rfcomm-socket> " +
            "[--verify-auth <identity.properties> | --handoff <identity.properties> <endpoint.properties> <video-socket> <paired-phone>]")
        exitProcess(2)
    }
    try {
        if (preflight) {
            val authentication = AccessoryAuthentication.load(Path.of(args[1]))
            val deployment = WirelessDeployment(Path.of(args[2]))
            authentication.checkSsid(deployment.ssid)
            DataOutputStream(System.out).apply {
                for (field in listOf(deployment.wifiInterface, deployment.ssid, deployment.passphrase)) {
                    val bytes = field.toByteArray()
                    writeInt(bytes.size)
                    write(bytes)
                }
                writeInt(deployment.channel)
                flush()
            }
            return
        }
        val authentication = if (verifyAuth || handoff) AccessoryAuthentication.load(Path.of(args[2])) else null
        val endpoint = if (handoff) WirelessDeployment(Path.of(args[3])).endpoint() else null
        LinuxIap2Stream.connect(Path.of(args[0])).use { stream ->
            Iap2Session.openWireless(stream, "VoltaOS").use { session ->
                if (!session.awaitReady(10_000)) throw IOException("iAP2 link did not negotiate")
                println("iAP2 link negotiated")
                if (authentication != null && endpoint != null) {
                    VideoMediaSink(Path.of(args[4])).use { authentication.handoff(session, endpoint, it, args[5]) }
                } else if (authentication != null) {
                    authentication.verify(session)
                    println("iPhone accepted the CarPlay accessory identity")
                }
            }
        }
    } catch (failure: IOException) {
        System.err.println(failure.message)
        exitProcess(1)
    } catch (_: MfiException) {
        System.err.println("iPhone authentication did not complete")
        exitProcess(1)
    } catch (_: GeneralSecurityException) {
        System.err.println("Cannot open or use the provisioned software authenticator")
        exitProcess(1)
    } catch (_: ServiceConfigurationError) {
        System.err.println("Cannot load the provisioned CarPlay authenticator")
        exitProcess(1)
    } catch (_: IllegalArgumentException) {
        System.err.println("Invalid CarPlay deployment identity")
        exitProcess(1)
    }
}
