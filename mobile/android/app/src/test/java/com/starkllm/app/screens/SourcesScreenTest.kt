package com.starkllm.app.screens

import androidx.activity.compose.BackHandler
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToIndex
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.style.ResolvedTextDirection
import com.starkllm.app.R
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.SourceDocument
import com.starkllm.app.data.SourcePlace
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.SourcesPage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** "Sources of this answer": the page behind the document names under an answer */
class SourcesScreenTest : ScreenTest() {
    private val languages = listOf("en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it")
    private val persian = "\u0645\u0647\u0644\u062a \u0641\u0633\u062e 3 \u0645\u0627\u0647 \u0627\u0633\u062a."
    private val german = "Die Frist ist drei Monate."
    private val used = listOf(
        SourceDocument("Miete.pdf", listOf(SourcePlace("Page 2 (OCR)", listOf(german, persian)), SourcePlace("Page 5", listOf("12.03.2027")))),
        SourceDocument("Notiz.txt", listOf(SourcePlace("Chunk 3", listOf(german)), SourcePlace("summary of the whole document"))),
    )
    private val sources = AnswerSources(listOf("Miete.pdf (Page 2 (OCR))", "Notiz.txt"), emptyList(), used)
    private fun device(language: String) = FLIP5.replaceFirst("de-", "$language-")
    private fun chat(s: AnswerSources) = Demo.state().copy(screen = Demo.chat, lines = listOf(ChatLine("user", "Frist?"), ChatLine("assistant", "Drei Monate.", sources = s)))
    private fun there(tag: String) = compose.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes().size

    @Test
    fun theButtonAndTheNamesOpenItAndBackReturnsToTheChat() {
        var left = 0
        show(fontScale = 1.0f) { a, vm ->
            BackHandler { left++ }
            ChatScreen(chat(sources), vm, Demo.chat, a, openDrawer = {})
        }
        for (tag in listOf("sources-button", "source-chips")) {
            assertEveryTapTargetIsLabelled()
            compose.onNodeWithTag(tag).performClick()
            compose.waitForIdle()
            assertEquals(1, there("sources-page"))
            assertTrue(nodesWithText(german).isNotEmpty())
            assertEquals("not over the chat: TalkBack would read both", 0, there("answer"))
            assertEveryTapTargetIsLabelled()
            activity.runOnUiThread { activity.onBackPressedDispatcher.onBackPressed() }
            compose.waitForIdle()
            assertEquals(0, there("sources-page"))
            assertEquals(1, there("answer"))
        }
        assertEquals("Back closed the page, not the chat", 0, left)
    }

    @Test
    fun theChatIsWhereItWas() {
        val lines = (1..30).flatMap { listOf(ChatLine("user", "Frage $it"), ChatLine("assistant", "Antwort $it.", sources = sources)) }
        show(fontScale = 1.0f) { a, vm -> ChatScreen(Demo.state().copy(screen = Demo.chat, lines = lines), vm, Demo.chat, a, openDrawer = {}) }
        compose.onNode(SemanticsMatcher.keyIsDefined(SemanticsActions.ScrollToIndex)).performScrollToIndex(1)
        compose.waitForIdle()
        assertTrue(nodesWithText("Antwort 1.").isNotEmpty())
        compose.onAllNodesWithTag("sources-button")[0].performClick()
        compose.waitForIdle()
        activity.runOnUiThread { activity.onBackPressedDispatcher.onBackPressed() }
        compose.waitForIdle()
        assertTrue("the first answer is still in sight", nodesWithText("Antwort 1.").isNotEmpty())
    }

    @Test
    fun anAnswerWithoutDocumentsHasNoButton() {
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chat(AnswerSources.NONE), vm, Demo.chat, a, openDrawer = {}) }
        assertEquals(0, there("sources-button"))
    }

    @Test
    fun anOlderPcShowsTheNamesAndNoSentenceAboutPassages() {
        show(fontScale = 1.0f) { _, _ -> SourcesPage(AnswerSources(listOf("Miete.pdf (Page 2)", "Notiz.txt"), emptyList()), "Miete") {} }
        assertEquals(2, there("source"))
        assertTrue(nodesWithText("Miete.pdf").isNotEmpty() && nodesWithText("Notiz.txt").isNotEmpty())
        assertEquals(0, there("passage"))
        assertTrue(nodesWithText(activity.getString(R.string.sources_note)).isEmpty())
        screenshot("sources-older-pc-de")
    }

    /** ten languages at the normal and the largest text: nothing cut, headings for TalkBack, each passage in its own direction */
    @Test
    fun inTenLanguagesAndAtTheLargestText() {
        for (language in languages) for (scale in listOf(1.0f, LARGEST_TEXT)) {
            show(device = device(language), fontScale = scale, theme = if (scale == 1.0f) "warm-light" else "warm-dark") { _, _ -> SourcesPage(sources, "Miete") {} }
            val where = "$language $scale"
            screenshot("sources-$language-${if (scale == 1.0f) "normal" else "largest"}")
            assertTrue("$where: ${cutTexts()}", cutTexts().isEmpty())
            val headings = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading)).fetchSemanticsNodes()
            assertTrue("$where: the title and each document are headings", headings.size >= if (scale == 1.0f) 3 else 1)
            val title = activity.getString(R.string.sources_title)
            assertEquals(where, title, compose.onNodeWithTag("sources-page").fetchSemanticsNode().config.getOrNull(SemanticsProperties.PaneTitle))
            assertTrue(where, nodesWithText(activity.getString(R.string.sources_note)).isNotEmpty())
            assertTrue("$where: the place in words of the app", nodesWithText("Page 2 (OCR)").isEmpty() && nodesWithText("Chunk").isEmpty())
            if (scale == 1.0f) assertTrue("$where: the summary in words of the app", nodesWithText(activity.getString(R.string.src_summary)).isNotEmpty())
            if (language != "en") assertTrue(where, nodesWithText("whole document").isEmpty())
            close()
        }
    }

    @Test
    fun aPassageKeepsItsOwnDirection() {
        for (language in listOf("fa", "ar", "de")) {
            show(device = device(language), fontScale = 1.0f) { _, _ -> SourcesPage(sources, "Miete") {} }
            val passages = compose.onAllNodesWithTag("passage", useUnmergedTree = true).fetchSemanticsNodes().map { n ->
                val r = mutableListOf<TextLayoutResult>()
                n.config[SemanticsActions.GetTextLayoutResult].action?.invoke(r)
                r.single()
            }
            for (r in passages) {
                val text = r.layoutInput.text.text
                val rtl = when (text) { persian -> true; german -> false; else -> language != "de" }     // digits alone: as the page
                assertEquals("$language: $text", rtl, r.getParagraphDirection(0) == ResolvedTextDirection.Rtl)
            }
            assertTrue("$language: both are there", passages.map { it.layoutInput.text.text }.containsAll(listOf(persian, german)))
            assertFalse("$language: word for word", passages.any { it.layoutInput.text.text.contains("\u2068") })
            close()
        }
    }
}
