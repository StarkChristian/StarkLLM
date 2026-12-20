package com.starkllm.app.ui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import com.google.zxing.BinaryBitmap
import com.google.zxing.DecodeHintType
import com.google.zxing.RGBLuminanceSource
import com.google.zxing.ReaderException
import com.google.zxing.common.GlobalHistogramBinarizer
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.multi.qrcode.QRCodeMultiReader
import com.starkllm.app.data.PairingInfo
import java.io.InputStream

/** The pairing code in a picture (a photo or screenshot of the PC's QR code); other codes in it are passed over */
internal fun pairingCodeIn(width: Int, height: Int, pixels: IntArray): String? {
    val source = RGBLuminanceSource(width, height, pixels)
    for (light in listOf(source, source.invert())) {
        for (bits in listOf(HybridBinarizer(light), GlobalHistogramBinarizer(light))) {
            val found = try {
                QRCodeMultiReader().decodeMultiple(BinaryBitmap(bits), mapOf(DecodeHintType.TRY_HARDER to true))
            } catch (e: ReaderException) {
                continue        // none seen this way
            }
            found.map { it.text }.firstOrNull { PairingInfo.parse(it) != null }?.let { return it }
        }
    }
    return null
}

/** The picture the user chose, read here on the phone; a large one smaller, so that a photo does not fill the memory */
internal fun readPairingPicture(context: Context, uri: Uri): String? {
    fun <T> read(block: (InputStream) -> T): T? = runCatching { context.contentResolver.openInputStream(uri)?.use(block) }.getOrNull()
    val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    read { BitmapFactory.decodeStream(it, null, size) }
    val longer = maxOf(size.outWidth, size.outHeight)
    if (longer <= 0) return null
    for (side in listOf(2000, 1000)) {
        var part = 1
        while (longer / part > side) part *= 2
        val options = BitmapFactory.Options().apply { inSampleSize = part; inPreferredConfig = Bitmap.Config.ARGB_8888 }
        val picture = read { BitmapFactory.decodeStream(it, null, options) } ?: continue
        val w = picture.width
        val h = picture.height
        val pixels = IntArray(w * h)
        picture.getPixels(pixels, 0, w, 0, 0, w, h)
        picture.recycle()
        pairingCodeIn(w, h, pixels)?.let { return it }
    }
    return null
}
