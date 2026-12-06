package org.voltaos.diplay

import com.shilapi.xcertplay.airplay.AirPlayIdentity
import com.shilapi.xcertplay.airplay.PairingStore
import java.io.IOException
import java.nio.channels.FileChannel
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.Path
import java.nio.file.StandardCopyOption.ATOMIC_MOVE
import java.nio.file.StandardCopyOption.REPLACE_EXISTING
import java.nio.file.StandardOpenOption.CREATE
import java.nio.file.StandardOpenOption.WRITE
import java.nio.file.attribute.PosixFilePermissions
import java.util.HexFormat
import java.util.Properties

/** Persists the local AirPlay pairing identity and controllers' public keys. */
internal class AirPlayPairingState private constructor(
    val identity: AirPlayIdentity,
    val controllers: PairingStore,
) {
    companion object {
        private const val KEY_SIZE = 32
        private const val PAIR_PREFIX = "controller."
        private const val MAX_CONTROLLERS = 32
        private const val MAX_STATE_BYTES = 64 * 1024
        private val directoryPermissions = PosixFilePermissions.fromString("rwx------")
        private val filePermissions = PosixFilePermissions.fromString("rw-------")
        private val fileAttributes = PosixFilePermissions.asFileAttribute(filePermissions)
        private val hex = HexFormat.of()

        fun defaultDirectory(): Path {
            val xdg = System.getenv("XDG_STATE_HOME")?.takeIf { it.isNotBlank() }
                ?.let(Path::of)?.takeIf(Path::isAbsolute)
            val base = xdg ?: Path.of(System.getProperty("user.home"), ".local", "state")
            return base.resolve("voltaos").resolve("diplay")
        }

        fun open(directory: Path): AirPlayPairingState {
            Files.createDirectories(directory, PosixFilePermissions.asFileAttribute(directoryPermissions))
            if (!Files.isDirectory(directory, NOFOLLOW_LINKS) ||
                Files.getPosixFilePermissions(directory, NOFOLLOW_LINKS) != directoryPermissions) {
                throw IOException("CarPlay pairing directory must have owner-only permissions")
            }

            val properties = locked(directory) {
                val existing = load(directory)
                if (existing != null) {
                    existing
                } else {
                    val generated = AirPlayIdentity.generate()
                    Properties().apply {
                        setProperty("pairingId", generated.pairingId)
                        setProperty("privateKey", hex.formatHex(generated.privateKey))
                        setProperty("publicKey", hex.formatHex(generated.publicKey))
                        save(directory, this)
                    }
                }
            }
            val pairingId = properties.getProperty("pairingId")?.takeIf { it.isNotBlank() && it.length <= 128 }
                ?: throw IOException("Invalid CarPlay pairing ID")
            val identity = AirPlayIdentity(key(properties, "privateKey"), key(properties, "publicKey"), pairingId)
            val controllerNames = properties.stringPropertyNames().filter { it.startsWith(PAIR_PREFIX) }
            if (controllerNames.size > MAX_CONTROLLERS) throw IOException("Too many stored CarPlay controllers")
            var loading = true
            val controllers = PairingStore { id, publicKey ->
                if (!loading) {
                    if (id.isBlank() || id.length > 256 || publicKey.size != KEY_SIZE)
                        throw IOException("Invalid CarPlay controller pairing")
                    locked(directory) {
                        val latest = load(directory) ?: throw IOException("CarPlay pairing state is unavailable")
                        if (latest.getProperty("pairingId") != pairingId)
                            throw IOException("CarPlay pairing identity changed during the session")
                        val name = PAIR_PREFIX + id
                        if (!latest.containsKey(name) &&
                            latest.stringPropertyNames().count { it.startsWith(PAIR_PREFIX) } >= MAX_CONTROLLERS) {
                            throw IOException("CarPlay pairing storage is full")
                        }
                        latest.setProperty(name, hex.formatHex(publicKey))
                        save(directory, latest)
                    }
                }
            }
            for (name in controllerNames) controllers.save(name.removePrefix(PAIR_PREFIX), key(properties, name))
            loading = false
            return AirPlayPairingState(identity, controllers)
        }

        private fun key(properties: Properties, name: String): ByteArray {
            val value = properties.getProperty(name)
            if (value == null || value.length != KEY_SIZE * 2) throw IOException("Invalid CarPlay pairing key")
            return try {
                hex.parseHex(value)
            } catch (_: IllegalArgumentException) {
                throw IOException("Invalid CarPlay pairing key")
            }
        }

        @Synchronized
        private fun <T> locked(directory: Path, operation: () -> T): T {
            val path = directory.resolve("pairing.lock")
            return FileChannel.open(path, setOf(CREATE, WRITE, NOFOLLOW_LINKS), fileAttributes).use { channel ->
                channel.lock().use { operation() }
            }
        }

        private fun load(directory: Path): Properties? {
            val path = directory.resolve("pairing.properties")
            if (!Files.exists(path, NOFOLLOW_LINKS)) return null
            if (!Files.isRegularFile(path, NOFOLLOW_LINKS) ||
                !filePermissions.containsAll(Files.getPosixFilePermissions(path, NOFOLLOW_LINKS)) ||
                Files.size(path) > MAX_STATE_BYTES) {
                throw IOException("CarPlay pairing state must be a private regular file")
            }
            return Properties().apply { Files.newInputStream(path, NOFOLLOW_LINKS).use { load(it) } }
        }

        private fun save(directory: Path, properties: Properties) {
            val temporary = Files.createTempFile(directory, "pairing-", ".tmp", fileAttributes)
            try {
                Files.newOutputStream(temporary).use { properties.store(it, null) }
                if (Files.size(temporary) > MAX_STATE_BYTES) throw IOException("CarPlay pairing state is too large")
                Files.move(temporary, directory.resolve("pairing.properties"), ATOMIC_MOVE, REPLACE_EXISTING)
            } finally {
                Files.deleteIfExists(temporary)
            }
        }
    }
}
