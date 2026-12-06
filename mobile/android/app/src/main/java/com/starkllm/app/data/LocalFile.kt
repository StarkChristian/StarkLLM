package com.starkllm.app.data

import android.system.ErrnoException
import android.system.OsConstants
import java.io.IOException

/** A file on the phone could not be read for sending: nothing is wrong with the connection or the PC */
class LocalFileException(val noSpace: Boolean, cause: Throwable? = null) : IOException("the file on the phone", cause) {
    companion object {
        fun of(e: Throwable): LocalFileException = e as? LocalFileException ?: LocalFileException(isNoSpace(e), e)
    }
}

/** the phone's storage is full (the app that offers the file could not prepare it) */
fun isNoSpace(e: Throwable): Boolean = generateSequence(e) { it.cause }.take(8).any {
    (it is ErrnoException && (it.errno == OsConstants.ENOSPC || it.errno == OsConstants.EDQUOT)) ||
        it.message?.let { m -> m.contains("ENOSPC") || m.contains("EDQUOT") } == true
}
