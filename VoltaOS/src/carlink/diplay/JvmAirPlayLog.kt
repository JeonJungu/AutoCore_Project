package android.util

import java.util.logging.Level
import java.util.logging.Logger

/** Logging calls retained by DiPlay's transport sources on the plain JVM. */
internal object Log {
    fun i(tag: String, message: String) = Logger.getLogger(tag).log(Level.FINE, message)
    fun w(tag: String, message: String, failure: Throwable? = null) =
        Logger.getLogger(tag).log(Level.WARNING, message, failure)
    fun e(tag: String, message: String, failure: Throwable? = null) =
        Logger.getLogger(tag).log(Level.SEVERE, message, failure)
}
