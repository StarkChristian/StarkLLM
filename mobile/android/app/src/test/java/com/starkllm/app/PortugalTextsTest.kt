package com.starkllm.app

import android.content.Context
import android.content.res.Configuration
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import java.io.File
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

    /** the texts of all files of res/values-<folder> by name */
    private fun texts(folder: String): Map<String, String> =
        (File("src/main/res/values-$folder").listFiles { f -> f.name.endsWith(".xml") } ?: emptyArray()).flatMap { f ->
            Regex("""<string name="([^"]+)"[^>]*>(.*?)</string>""", RegexOption.DOT_MATCHES_ALL).findAll(f.readText()).map { it.groupValues[1] to it.groupValues[2] }
        }.toMap()

    @Test
    fun noBrazilianWordsFallThroughToPortugal() {
        val brazil = texts("pt")
        val portugal = texts("pt-rPT")
        assertTrue("the Brazilian texts were not found", brazil.size > 100)
        // words and forms only Brazil uses; "Configurações" and "Celular" are the computer's own menu names
        val brazilian = Regex("""(?U)\b(celular|câmera|tela|você|arquivos?|usuários?|meus|minhas|confira|vá em|baixar|salvar|excluir|compartilhar|equipe|acessar|gerenciar|contato|entender|sozinha|não tem mais|(?!comando)\w{3,}[aei]ndo)\b""", RegexOption.IGNORE_CASE)
        val through = brazil.filterKeys { it !in portugal }.mapNotNull { (name, text) ->
            val plain = text.replace("Configurações &gt; Celular", "")
            brazilian.find(plain)?.let { "$name: ${it.value}" }
        }
        assertEquals("Brazilian texts a phone in Portugal shows (add them to values-pt-rPT)", emptyList<String>(), through)
        assertEquals("Computador não está online", text("pt-PT", R.string.pc_not_online_short))
        assertEquals("Definições", text("pt-PT", R.string.nav_settings))
    }
}
