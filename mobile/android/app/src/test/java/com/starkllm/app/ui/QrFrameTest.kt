package com.starkllm.app.ui

import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.NotFoundException
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeReader
import com.google.zxing.qrcode.QRCodeWriter
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test

/**
 * The live camera's reading of the pairing code. A very bright computer screen gives the camera a code of little
 * contrast (light grey on a slightly lighter grey): the local threshold sees only white there, one threshold for the
 * whole picture still reads it.
 */
class QrFrameTest {
    // the dense code of a PC that can be reached away from home (it carries the relay's id)
    private val link = "starkllm://pair?v=1&n=PC-A&a=192.168.0.47&p=47615&f=${"A".repeat(43)}&c=${"b".repeat(22)}&r=${"c".repeat(43)}"

    /** a camera frame's brightness plane, [stride] bytes a row: the code in its middle, [dark] on [light] */
    private fun frame(w: Int, h: Int, stride: Int, dark: Int, light: Int): ByteArray {
        val m = QRCodeWriter().encode(link, BarcodeFormat.QR_CODE, 600, 600)
        val left = (w - m.width) / 2
        val top = (h - m.height) / 2
        val out = ByteArray(stride * h) { light.toByte() }
        for (y in 0 until m.height) for (x in 0 until m.width) if (m.get(x, y)) out[(top + y) * stride + left + x] = dark.toByte()
        return out
    }

    @Test
    fun aClearCodeIsRead() {
        assertEquals(link, qrInFrame(frame(1280, 720, 1280, 20, 235), 1280, 1280, 720))
        assertEquals("rows longer than the picture", link, qrInFrame(frame(1280, 720, 1344, 20, 235), 1344, 1280, 720))
    }

    @Test
    fun aWashedOutCodeOnABrightScreenIsRead() {
        val pale = frame(1280, 720, 1280, 220, 240)
        // the reading the live camera had before: nothing found
        assertThrows(NotFoundException::class.java) {
            QRCodeReader().decode(BinaryBitmap(HybridBinarizer(PlanarYUVLuminanceSource(pale, 1280, 720, 0, 0, 1280, 720, false))), mapOf(DecodeHintType.TRY_HARDER to true))
        }
        assertEquals(link, qrInFrame(pale, 1280, 1280, 720))
    }

    @Test
    fun noCodeNoText() {
        assertNull(qrInFrame(ByteArray(1280 * 720) { 200.toByte() }, 1280, 1280, 720))
    }

    @Test
    fun darkerByStepsAsFarAsTheCameraAllows() {
        assertEquals(listOf(0, -6, -12), exposureSteps(-12, 12, 1.0 / 6))          // +-2 stops in sixths
        assertEquals(listOf(0, -3, -6, -9), exposureSteps(-9, 9, 1.0 / 3))          // +-3 stops in thirds
        assertEquals(listOf(0, -2, -4), exposureSteps(-4, 4, 0.5))
        assertEquals("no exposure compensation", listOf(0), exposureSteps(0, 0, 1.0))
        assertEquals("only brighter", listOf(0), exposureSteps(2, 6, 0.5))
    }
}
