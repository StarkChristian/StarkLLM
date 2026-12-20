package com.starkllm.app.data

import okhttp3.RequestBody
import okio.Buffer
import okio.BufferedSink
import okio.ForwardingSink
import okio.buffer

/** Says how much of [inner] went out (0 to 1, once per percent); nothing when its size is not known */
internal class CountedBody(private val inner: RequestBody, private val onSent: (Float) -> Unit) : RequestBody() {
    override fun contentType() = inner.contentType()
    override fun contentLength() = inner.contentLength()
    override fun isOneShot() = inner.isOneShot()

    override fun writeTo(sink: BufferedSink) {
        val total = contentLength()
        if (total <= 0) return inner.writeTo(sink)
        var sent = 0L
        var said = -1
        val counted = object : ForwardingSink(sink) {
            override fun write(source: Buffer, byteCount: Long) {
                super.write(source, byteCount)
                sent += byteCount
                val percent = (sent * 100 / total).toInt().coerceAtMost(100)
                if (percent != said) {
                    said = percent
                    onSent(percent / 100f)
                }
            }
        }.buffer()
        inner.writeTo(counted)
        counted.flush()
    }
}
