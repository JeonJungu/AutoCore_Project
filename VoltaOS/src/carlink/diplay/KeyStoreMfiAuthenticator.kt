package org.voltaos.diplay

import com.shilapi.xcertplay.mfi.MfiAuthenticator
import java.io.IOException
import java.io.InputStream
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.Path
import java.nio.file.attribute.PosixFilePermissions
import java.security.KeyStore
import java.security.PrivateKey
import java.security.SecureRandom
import java.security.Signature
import java.security.cert.CertificateFactory
import java.security.cert.X509Certificate
import java.security.interfaces.ECPublicKey
import java.util.Properties

/** Software MFi v3 using an independently provisioned accessory identity. */
internal class KeyStoreMfiAuthenticator private constructor(
    private val key: PrivateKey,
    private val certificate: ByteArray,
) : MfiAuthenticator {
    override fun protocolMajor(): Int = 3

    override fun readCertificate(maximumOutputLength: Int): ByteArray {
        require(certificate.size <= maximumOutputLength)
        return certificate.copyOf()
    }

    override fun signChallenge(challenge: ByteArray): ByteArray {
        require(challenge.size == 32)
        return Signature.getInstance("NONEwithECDSAinP1363Format").run {
            initSign(key)
            update(challenge)
            sign()
        }
    }

    companion object {
        private val privatePermissions = PosixFilePermissions.fromString("rw-------")

        internal fun fromKeyStore(
            keyStore: InputStream, password: CharArray, alias: String, certificate: ByteArray,
        ): KeyStoreMfiAuthenticator {
            require(certificate.size in 1..16384)
            val store = KeyStore.getInstance("PKCS12").apply { load(keyStore, password) }
            val key = store.getKey(alias, password) as? PrivateKey ?: throw IOException("Missing accessory key")
            val leaf = store.getCertificate(alias) as? X509Certificate ?: throw IOException("Missing accessory certificate")
            leaf.checkValidity()
            val publicKey = leaf.publicKey as? ECPublicKey ?: throw IOException("Accessory certificate must use P-256")
            if (publicKey.params.order.toString(16) !=
                "ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551") {
                throw IOException("Accessory certificate must use P-256")
            }
            val certificates = CertificateFactory.getInstance("X.509").generateCertificates(certificate.inputStream())
            if (leaf !in certificates) throw IOException("Accessory certificate bundle does not match the keystore")
            val provider = KeyStoreMfiAuthenticator(key, certificate.copyOf())
            val challenge = ByteArray(32).also(SecureRandom()::nextBytes)
            val verified = Signature.getInstance("NONEwithECDSAinP1363Format").run {
                initVerify(publicKey)
                update(challenge)
                verify(provider.signChallenge(challenge))
            }
            if (!verified) throw IOException("Accessory key does not match its certificate")
            return provider
        }

        internal fun load(config: Path): KeyStoreMfiAuthenticator {
            val settings = Properties().apply { readPrivate(config, 8192).inputStream().use { load(it) } }
            val base = config.toAbsolutePath().parent
            fun field(name: String) =
                settings.getProperty(name) ?: throw IOException("Missing software signer setting $name")
            val input = readPrivate(base.resolve(field("passwordFile")), 1024)
            val password = try {
                val end = if (input.last() == '\n'.code.toByte()) input.lastIndex else input.size
                val length = if (end > 0 && input[end - 1] == '\r'.code.toByte()) end - 1 else end
                require(length > 0 && (0 until length).all { input[it].toInt() in 32..126 })
                CharArray(length) { input[it].toInt().toChar() }
            } finally {
                input.fill(0)
            }
            try {
                val bytes = readPrivate(base.resolve(field("keyStore")), 128 * 1024)
                try {
                    val certificate = readPrivate(base.resolve(field("certificateBundle")), 16384)
                    return fromKeyStore(bytes.inputStream(), password, field("alias"), certificate)
                } finally {
                    bytes.fill(0)
                }
            } finally {
                password.fill('\u0000')
            }
        }

        private fun readPrivate(path: Path, maximumBytes: Int): ByteArray {
            if (!Files.isRegularFile(path, NOFOLLOW_LINKS) ||
                !privatePermissions.containsAll(Files.getPosixFilePermissions(path, NOFOLLOW_LINKS))) {
                throw IOException("Software signer files must be owner-only regular files")
            }
            return Files.newInputStream(path, NOFOLLOW_LINKS).use { stream ->
                val bytes = stream.readNBytes(maximumBytes + 1)
                if (bytes.isEmpty() || bytes.size > maximumBytes) {
                    bytes.fill(0)
                    throw IOException("Invalid software signer file size")
                }
                bytes
            }
        }
    }
}
