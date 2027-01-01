package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Test

class ThemeScaleTest {
    @Test
    fun `larger system text is followed by 40 percent`() {
        assertEquals(1f, dampedFontScale(1f), 0.001f)
        assertEquals(1.12f, dampedFontScale(1.3f), 0.001f)
        assertEquals(1.4f, dampedFontScale(2f), 0.001f)
        assertEquals(0.85f, dampedFontScale(0.85f), 0.001f)
    }

    @Test
    fun `a larger display zoom is followed by half`() {
        assertEquals(3.09375f, dampedDensity(510f / 160f, 480f / 160f), 0.001f)
        assertEquals(3f, dampedDensity(3f, 3f), 0.001f)
        assertEquals(2.5f, dampedDensity(2.5f, 3f), 0.001f)
    }

    @Test
    fun `48 dp of the phone to touch at any display zoom`() {
        // the Flip5 at a raised zoom: 510 dpi on a 480 dpi screen; the app's dp is smaller, its touch size larger
        val app = dampedDensity(510f / 160f, 480f / 160f)
        assertEquals(48f, touchTarget(510f / 160f, app).value * app / (510f / 160f), 0.01f)
        assertEquals(48f, touchTarget(3f, 3f).value, 0.001f)
        assertEquals(48f, touchTarget(2.5f, 2.5f).value, 0.001f)
    }
}
