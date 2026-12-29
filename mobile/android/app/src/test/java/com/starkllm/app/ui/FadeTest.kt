package com.starkllm.app.ui

import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/**
 * The Today page fades out at its bottom while there is more below (an Arabic deadlines card stopped hard against the New
 * chat button), and shows its last line fully once scrolled to the end.
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36], qualifiers = "w300dp-h300dp-mdpi")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class FadeTest {
    @get:Rule
    val compose = createComposeRule()

    private lateinit var scroll: ScrollState

    private fun page(contentHeight: Int) {
        compose.setContent {
            scroll = rememberScrollState()
            Box(Modifier.size(200.dp).background(Color.White).testTag("box")) {
                Column(Modifier.size(200.dp).fadeBottomWhileMore(scroll).verticalScroll(scroll)) {
                    Box(Modifier.fillMaxWidth().height(contentHeight.dp).background(Color.Black))
                }
            }
        }
    }

    /** the red channel of the picture's pixel at [y], in the middle: 0 = the black content, 255 = the white behind it */
    private fun redAt(y: Int): Int {
        val bitmap = compose.onNodeWithTag("box").captureToImage().asAndroidBitmap()
        return android.graphics.Color.red(bitmap.getPixel(bitmap.width / 2, y))
    }

    @Test
    fun fadesTheBottomWhileThereIsMoreBelow() {
        page(contentHeight = 600)
        assertEquals("top is the content", 0, redAt(10))
        assertTrue("bottom edge fades to what is behind", redAt(199) > 200)
    }

    @Test
    fun showsTheLastLineFullyAtTheEnd() {
        page(contentHeight = 600)
        compose.runOnIdle { runBlocking { scroll.scrollTo(scroll.maxValue) } }
        compose.waitForIdle()
        assertEquals(0, redAt(199))
    }

    @Test
    fun aShortPageIsNotFaded() {
        page(contentHeight = 200)
        assertEquals(0, redAt(199))
    }
}
