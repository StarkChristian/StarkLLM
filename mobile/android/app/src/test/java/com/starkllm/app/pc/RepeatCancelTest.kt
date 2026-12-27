package com.starkllm.app.pc

import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.Config

/** Temporary (removed before merge): s41 and s42 thirty times each, every run in a fresh app, to show they are no longer flaky */
@RunWith(ParameterizedRobolectricTestRunner::class)
@Config(sdk = [36])
class RepeatCancelTest(@Suppress("unused") private val run: Int) {
    companion object {
        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters(name = "run {0}")
        fun runs(): List<Array<Any>> = (1..30).map { arrayOf<Any>(it) }
    }

    private fun once(test: RealPcTest.() -> Unit) {
        val t = RealPcTest()
        t.keystore()
        try { t.test() } finally { t.stop() }
    }

    @Test
    fun s41() = once { s41_aDocumentOnItsWayCanBeCancelled() }

    @Test
    fun s42() = once { s42_twoDocumentsGoOneAfterTheOtherAndCancelMeansBoth() }
}
