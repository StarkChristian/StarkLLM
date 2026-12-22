package com.starkllm.app.ui

import android.graphics.Bitmap
import android.graphics.Color
import android.net.Uri
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import com.starkllm.app.data.PairingInfo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream

/** Pairing by a picture of the PC's QR code, and by the link the PC copies beside it */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class PairingPictureTest {
    private val link = "starkllm://pair?v=1&n=PC-A&a=192.168.0.47&p=47615&f=${"A".repeat(43)}&c=${"b".repeat(22)}"

    /** codes on a page, [dark]: a light code on black, as a screenshot of a dark window */
    private fun page(width: Int, height: Int, dark: Boolean, vararg codes: Triple<String, Int, Int>): IntArray {
        val paper = if (dark) Color.BLACK else Color.WHITE
        val ink = if (dark) Color.WHITE else Color.BLACK
        val out = IntArray(width * height) { paper }
        for ((text, left, top) in codes) {
            val m = QRCodeWriter().encode(text, BarcodeFormat.QR_CODE, 400, 400)
            for (y in 0 until m.height) for (x in 0 until m.width) if (m.get(x, y)) out[(top + y) * width + left + x] = ink
        }
        return out
    }

    @Test
    fun theCodeInAPicture() {
        assertEquals(link, pairingCodeIn(500, 500, page(500, 500, false, Triple(link, 50, 50))))
        assertEquals("light on dark", link, pairingCodeIn(500, 500, page(500, 500, true, Triple(link, 50, 50))))
        assertNull("a picture without a code", pairingCodeIn(300, 300, IntArray(90_000) { Color.WHITE }))
    }

    @Test
    fun anotherCodeBesideItIsPassedOver() {
        val both = page(1000, 500, false, Triple("https://example.com/a-poster-on-the-wall", 30, 50), Triple(link, 560, 50))
        assertEquals(link, pairingCodeIn(1000, 500, both))
        assertNull("only another code", pairingCodeIn(500, 500, page(500, 500, false, Triple("https://example.com/", 50, 50))))
    }

    @Test
    fun aLargePhotoIsReadFromItsAddress() {
        val context = ApplicationProvider.getApplicationContext<android.app.Application>()
        val w = 4200
        val h = 3000
        val photo = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.WHITE) }
        val m = QRCodeWriter().encode(link, BarcodeFormat.QR_CODE, 2000, 2000)
        val code = IntArray(m.width * m.height) { if (m.get(it % m.width, it / m.width)) Color.BLACK else Color.WHITE }
        photo.setPixels(code, 0, m.width, 900, 400, m.width, m.height)
        val bytes = ByteArrayOutputStream().also { photo.compress(Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
        val uri = Uri.parse("content://pictures/1")
        shadowOf(context.contentResolver).registerInputStreamSupplier(uri) { ByteArrayInputStream(bytes) }
        assertEquals(link, readPairingPicture(context, uri))
        assertNull("no picture there", readPairingPicture(context, Uri.parse("content://pictures/2")))
    }

    @Test
    fun theLinkInAPastedText() {
        for (text in listOf(link, "  $link\n", "From the PC: $link\nSee you", link.replace("starkllm:", "StarkLLM:"))) {
            assertEquals(text, "PC-A", PairingInfo.parse(PairingInfo.linkIn(text))?.pcName)
        }
        for (text in listOf("", "hello", "https://example.com/pair?v=1", "starkllm://pair?v=1&n=PC-A&a=8.8.8.8&p=47615&f=${"A".repeat(43)}&c=${"b".repeat(22)}")) {
            assertNull(text, PairingInfo.parse(PairingInfo.linkIn(text)))
        }
    }
}
