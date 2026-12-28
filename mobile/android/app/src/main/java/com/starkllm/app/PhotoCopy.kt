package com.starkllm.app

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.media.ExifInterface
import java.io.ByteArrayOutputStream
import java.io.File

/**
 * A small upright copy of a photo of a letter, for the PC's quick look before the photo itself is sent
 * (PhoneUploads.problems, backend services/photo_quality.py). The PC looks at 1000 pixels at most; the copy has a bit
 * more and stays well under what the PC's phone link takes in one piece (1 MB, desktop/phonelink.js).
 */
internal class PhotoCopy(val jpeg: ByteArray, val width: Int, val height: Int) {
    companion object {
        const val SIDE = 1280
        private const val MAX_BYTES = 900 * 1024

        /** The longest side of the decoded picture stays at least [side] (a power of two, as BitmapFactory takes it) */
        fun sampleSize(width: Int, height: Int, side: Int = SIDE): Int {
            var sample = 1
            while (maxOf(width, height) / (sample * 2) >= side) sample *= 2
            return sample
        }

        /** Degrees the camera's EXIF note says the picture must be turned to stand upright */
        fun turn(orientation: Int): Int = when (orientation) {
            ExifInterface.ORIENTATION_ROTATE_90, ExifInterface.ORIENTATION_TRANSPOSE -> 90
            ExifInterface.ORIENTATION_ROTATE_180 -> 180
            ExifInterface.ORIENTATION_ROTATE_270, ExifInterface.ORIENTATION_TRANSVERSE -> 270
            else -> 0
        }

        /** null when the file is no picture Android can read */
        fun of(file: File): PhotoCopy? {
            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
            BitmapFactory.decodeFile(file.path, bounds)
            if (bounds.outWidth <= 0 || bounds.outHeight <= 0) return null
            val decoded = BitmapFactory.decodeFile(file.path, BitmapFactory.Options().apply { inSampleSize = sampleSize(bounds.outWidth, bounds.outHeight) })
                ?: return null
            val degrees = turn(runCatching { ExifInterface(file.path).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL) }.getOrDefault(0))
            val scale = minOf(1f, SIDE.toFloat() / maxOf(decoded.width, decoded.height))
            val matrix = Matrix().apply {
                postScale(scale, scale)
                postRotate(degrees.toFloat())
            }
            val copy = Bitmap.createBitmap(decoded, 0, 0, decoded.width, decoded.height, matrix, true)
            if (copy !== decoded) decoded.recycle()
            val out = ByteArrayOutputStream()
            for (quality in intArrayOf(85, 60)) {
                out.reset()
                copy.compress(Bitmap.CompressFormat.JPEG, quality, out)
                if (out.size() <= MAX_BYTES) break
            }
            copy.recycle()
            val sideways = degrees == 90 || degrees == 270
            return PhotoCopy(out.toByteArray(), if (sideways) bounds.outHeight else bounds.outWidth, if (sideways) bounds.outWidth else bounds.outHeight)
        }
    }
}
