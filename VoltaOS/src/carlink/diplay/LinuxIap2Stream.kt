package org.voltaos.diplay

import com.shilapi.xcertplay.transport.BlockingDuplexByteStream
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.StandardProtocolFamily
import java.net.UnixDomainSocketAddress
import java.nio.ByteBuffer
import java.nio.channels.SelectionKey
import java.nio.channels.Selector
import java.nio.channels.SocketChannel
import java.nio.file.Path
import java.util.concurrent.TimeUnit

/** Local Linux socket carrying RFCOMM bytes to DiPlay's unmodified iAP2 worker. */
internal class LinuxIap2Stream(private val channel: SocketChannel) : BlockingDuplexByteStream {
    private val readSelector = Selector.open()
    private val writeSelector = try {
        Selector.open()
    } catch (failure: IOException) {
        readSelector.close()
        throw failure
    }

    init {
        try {
            channel.configureBlocking(false)
            channel.register(readSelector, SelectionKey.OP_READ)
            channel.register(writeSelector, SelectionKey.OP_WRITE)
        } catch (failure: IOException) {
            close()
            throw failure
        }
    }

    override fun recv(maxBytes: Int, timeoutMillis: Long): ByteArray? {
        require(maxBytes > 0 && timeoutMillis >= 0)
        val output = ByteBuffer.allocate(minOf(maxBytes, 8192))
        val start = System.nanoTime()
        do {
            val count = channel.read(output)
            if (count < 0) return ByteArray(0)
            if (count > 0) return output.array().copyOf(count)
        } while (waitFor(readSelector, start, timeoutMillis))
        return null
    }

    override fun send(data: ByteArray) {
        val input = ByteBuffer.wrap(data)
        val start = System.nanoTime()
        while (input.hasRemaining()) {
            if (channel.write(input) == 0 && !waitFor(writeSelector, start, 5_000)) {
                // Some bytes may have been transmitted. Continuing would corrupt the stream.
                close()
                throw SocketTimeoutException("iAP2 write timed out")
            }
        }
    }

    override fun close() {
        try {
            channel.close()
        } finally {
            try {
                readSelector.close()
            } finally {
                writeSelector.close()
            }
        }
    }

    private fun waitFor(selector: Selector, started: Long, timeoutMillis: Long): Boolean {
        val elapsed = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started)
        val remaining = timeoutMillis - elapsed
        if (remaining <= 0) return false
        selector.select(remaining)
        selector.selectedKeys().clear()
        return true
    }

    companion object {
        fun connect(path: Path): LinuxIap2Stream {
            val channel = SocketChannel.open(StandardProtocolFamily.UNIX)
            try {
                channel.connect(UnixDomainSocketAddress.of(path))
                return LinuxIap2Stream(channel)
            } catch (failure: Exception) {
                channel.close()
                throw failure
            }
        }
    }
}
