package com.starkllm.app

import android.content.Context
import android.content.res.Configuration
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import java.util.Locale

/**
 * Portugal gets its own Portuguese (values-pt-rPT, 2.10): "telemóvel", "ecrã", "aceder"; Brazil and a plain "pt" keep the
 * Brazilian texts. On a tablet Portugal says "dispositivo", as Brazil does there (values-pt-rPT-sw600dp). In the 2.9.0
 * phone check, a phone set to Portugal Portuguese showed the Brazilian words.
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class PortugalTextsTest {
    private val app: Context = ApplicationProvider.getApplicationContext()

    private fun text(tag: String, id: Int, tablet: Boolean = false): String {
        val config = Configuration(app.resources.configuration).apply {
            setLocale(Locale.forLanguageTag(tag))
            smallestScreenWidthDp = if (tablet) 800 else 360
            screenWidthDp = smallestScreenWidthDp
        }
        return app.createConfigurationContext(config).getString(id)
    }

    @Test
    fun portugalHasItsOwnWords() {
        val unreachable = text("pt-PT", R.string.error_unreachable)
        assertTrue(unreachable, "telemóvel" in unreachable && "aceder" in unreachable)
        assertTrue(text("pt-PT", R.string.app_lock_unavailable).contains("ecrã"))
    }

    @Test
    fun brazilAndPlainPortugueseKeepTheBrazilianWords() {
        for (tag in listOf("pt-BR", "pt")) {
            val unreachable = text(tag, R.string.error_unreachable)
            assertTrue("$tag: $unreachable", "celular" in unreachable)
            assertFalse("$tag: $unreachable", "telemóvel" in unreachable)
        }
    }

    @Test
    fun onATabletPortugalSaysDevice() {
        val unreachable = text("pt-PT", R.string.error_unreachable, tablet = true)
        assertTrue(unreachable, "dispositivo" in unreachable && "aceder" in unreachable)
        assertFalse(unreachable, "telemóvel" in unreachable)
    }
}
