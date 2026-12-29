package com.starkllm.app

import android.media.ExifInterface
import com.starkllm.app.ui.photoProblemText
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** "Check the photo" before a photo of a letter is sent (PhotoCopy.kt, ui/Photos.kt, backend services/photo_quality.py) */
class PhotoCoachTest {
    @Test
    fun theCopyKeepsAtLeastItsSideAndIsDecodedSmall() {
        assertEquals(2, PhotoCopy.sampleSize(4000, 3000))      // 2000 px decoded, then scaled to 1280
        assertEquals(4, PhotoCopy.sampleSize(8160, 6120))      // a 50-megapixel camera: 2040 px
        assertEquals(1, PhotoCopy.sampleSize(2000, 1500))
        assertEquals(1, PhotoCopy.sampleSize(800, 600))         // a small photo stays as it is (the PC says "small")
    }

    @Test
    fun theCameraNoteTurnsTheCopyUpright() {
        assertEquals(90, PhotoCopy.turn(ExifInterface.ORIENTATION_ROTATE_90))
        assertEquals(180, PhotoCopy.turn(ExifInterface.ORIENTATION_ROTATE_180))
        assertEquals(270, PhotoCopy.turn(ExifInterface.ORIENTATION_ROTATE_270))
        assertEquals(0, PhotoCopy.turn(ExifInterface.ORIENTATION_NORMAL))
        assertEquals(0, PhotoCopy.turn(0))
    }

    @Test
    fun everyWordOfThePcHasItsTextAndAnUnknownOneIsNotSaid() {
        for (p in listOf("dark", "bright", "blurry", "cut", "shadow", "small", "tilted")) assert(photoProblemText(p) != null) { p }
        assertNull(photoProblemText("upside-down"))
        assertEquals(R.string.photo_dark, photoProblemText("dark"))
    }
}
