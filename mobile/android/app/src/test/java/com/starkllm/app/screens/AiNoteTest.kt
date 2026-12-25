package com.starkllm.app.screens

import android.content.res.Configuration
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.onNodeWithTag
import com.starkllm.app.R
import com.starkllm.app.ui.ChatScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Locale

/**
 * In every chat, under the message box, the always visible note that the user talks to an AI (EU AI Act Art. 50(1); the
 * same sentence as on the PC). Plain text, read by TalkBack with the field; in all eleven languages, right to left in
 * Persian and Arabic.
 */
class AiNoteTest : ScreenTest() {
    private val languages = listOf("en", "de", "es", "fr", "it", "pt", "tr", "ja", "zh", "ar", "fa")
    private val state = Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines)

    @Test
    fun theNoteIsUnderTheMessageBoxInEveryLanguage() {
        for (language in languages) {
            show(device = FLIP5.replaceFirst("de-", "$language-")) { a, vm -> ChatScreen(state, vm, Demo.chat, a, openDrawer = {}) }
            val note = compose.onNodeWithTag("ai-note", useUnmergedTree = true).fetchSemanticsNode()
            val text = note.config.getOrNull(SemanticsProperties.Text)?.joinToString("") { it.text }.orEmpty()
            assertEquals("$language: the note's text", activity.getString(R.string.ai_note), text)
            assertTrue("$language: the note is on the screen", note.boundsInRoot.height > 0f)
            assertTrue("$language: not a pop-up or live region", note.config.getOrNull(SemanticsProperties.LiveRegion) == null)
            if (language == "en" || language == "ar") screenshot("ai-note-$language")
            close()
        }
    }

    @Test
    fun everyLanguageHasItsOwnText() {
        val english = textIn(Locale.ENGLISH)
        for (language in languages.drop(1)) {
            assertNotEquals("$language is translated", english, textIn(Locale.forLanguageTag(language)))
        }
        assertEquals("You are talking to an AI, not to a person. Answers can contain mistakes.", english)
        assertEquals(
            "Portugal has its own wording",
            "Está a falar com uma IA, não com uma pessoa. As respostas podem conter erros.",
            textIn(Locale.forLanguageTag("pt-PT")),
        )
    }

    private fun textIn(locale: Locale): String {
        val app = androidx.test.core.app.ApplicationProvider.getApplicationContext<android.app.Application>()
        val config = Configuration(app.resources.configuration).apply { setLocale(locale) }
        return app.createConfigurationContext(config).getString(R.string.ai_note)
    }
}
