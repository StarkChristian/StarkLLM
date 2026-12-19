package com.starkllm.app.screens

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.DocumentsScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.LocalNavigate
import com.starkllm.app.ui.PairScreen
import com.starkllm.app.ui.PrivacyScreen
import com.starkllm.app.ui.SettingsScreen
import com.starkllm.app.ui.ThisPcScreen
import com.starkllm.app.ui.Mode
import com.starkllm.app.ui.Words
import com.starkllm.app.ui.shownModes
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Design B, "violet glass" (owner, 7 Dec): the screens in English, Persian and Arabic, in the two default colours
 * (14 Dec 2026: the warm Paper colours light, the warm brown dark), with the floating pill as in the app. The screenshots are named
 * b-<screen>-<language>-<theme>.png (build/outputs/screens).
 */
class DesignBTest : ScreenTest() {
    private val languages = listOf("en", "fa", "ar")
    private val themes = listOf("warm-light", "warm-dark")
    private val chatState = Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines + com.starkllm.app.data.ChatLine("assistant",
        "Die Nachzahlung ist bis zum 01.12.2026 zu überweisen.", com.starkllm.app.data.AnswerSources(listOf("Steuerbescheid-2025.pdf (Page 2)"), emptyList())))

    private fun device(language: String) = FLIP5.replaceFirst("de-", "$language-")

    private fun each(name: String, device: (String) -> String = ::device, content: @androidx.compose.runtime.Composable (com.starkllm.app.ScreensTestActivity, com.starkllm.app.AppViewModel) -> Unit) {
        for (language in languages) for (theme in themes) {
            show(device = device(language), fontScale = 1.0f, theme = theme) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) { content(a, vm) }
            }
            screenshot("b-$name-$language-$theme")
            close()
        }
    }

    @Test fun home() = each("home") { a, vm -> HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }
    @Test fun chat() = each("chat") { a, vm -> ChatScreen(chatState, vm, Demo.chat, a) }
    @Test fun documents() = each("documents") { _, vm -> DocumentsScreen(Demo.state().copy(screen = Screen.Documents), vm, openDrawer = {}) }
    @Test fun deadlines() = each("deadlines") { _, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
    @Test fun settings() = each("settings") { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
    @Test fun privacy() = each("privacy") { a, vm -> PrivacyScreen(Demo.state(level = "manage").copy(screen = Screen.Privacy), vm, a, openDrawer = {}) }
    @Test fun thisPc() = each("pc") { a, vm -> ThisPcScreen(Demo.state(level = "manage").copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
    @Test fun pairing() = each("pair") { _, vm -> PairScreen(com.starkllm.app.UiState(screen = Screen.Pair), vm) }
    @Test fun empty() = each("empty") { _, vm ->
        DocumentsScreen(Demo.state().copy(screen = Screen.Documents, home = Demo.home.copy(recent = emptyList()), workspaces = emptyList()), vm, openDrawer = {})
    }
    @Test fun cover() = each("cover", device = { COVER.replaceFirst("de-", "$it-") }) { a, vm -> HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }

    @Test
    fun lucyAnswersInsteadOfTheKnot() {
        show(theme = "doodle-night") { a, vm -> ChatScreen(chatState, vm, Demo.chat, a) }
        assertEquals(2, compose.onAllNodesWithTag("lucy-avatar", useUnmergedTree = true).fetchSemanticsNodes().size)
    }

    /**
     * A German answer in the Persian interface starts on the left, by its own direction, whether or not source chips
     * are under it (the one with chips was on the right before).
     */
    @Test
    fun aGermanAnswerIsLeftAlignedInPersianWithOrWithoutChips() {
        show(device = device("fa"), fontScale = 1.0f, theme = "doodle-night") { a, vm -> ChatScreen(chatState, vm, Demo.chat, a) }
        val paragraphs = compose.onAllNodesWithTag("answer-paragraph", useUnmergedTree = true).fetchSemanticsNodes()
        assertEquals(2, paragraphs.size)
        paragraphs.forEach { n ->
            val results = mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
            n.config[androidx.compose.ui.semantics.SemanticsActions.GetTextLayoutResult].action?.invoke(results)
            val r = results.single()
            val text = r.layoutInput.text.text
            assertTrue("left to right: $text", !r.getParagraphDirection(0).equals(androidx.compose.ui.text.style.ResolvedTextDirection.Rtl))
            assertTrue("starts on the left: $text (${r.getLineLeft(0)})", r.getLineLeft(0) < 2f)
            // the box is the full width of the answer: a short line ends well before its right edge
        }
        val short = paragraphs.map { n ->
            val results = mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
            n.config[androidx.compose.ui.semantics.SemanticsActions.GetTextLayoutResult].action?.invoke(results)
            results.single()
        }.first { it.lineCount == 1 }
        assertTrue("a short answer does not fill the line", short.getLineRight(0) < short.size.width - 20f)
    }

    @Test
    fun thePillIsOnTheMainPlacesAndNamesTheSelectedOne() {
        show(theme = "paper") { a, vm ->
            CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) { HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }
        }
        compose.onNodeWithTag("nav-pill", useUnmergedTree = true).assertExists()
        assertTrue(nodesWithText(activity.getString(R.string.nav_home)).isNotEmpty())
        assertEveryTapTargetIsLabelled()
    }

    @Test
    fun noPillOnTheCoverScreen() {
        show(device = COVER, theme = "paper") { a, vm ->
            CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) { HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }
        }
        compose.onNodeWithTag("nav-pill", useUnmergedTree = true).assertDoesNotExist()
    }

    /** "Confidential" is shown only while the PC is in it (owner, 8 Dec): not in Connected or Offline */
    @Test
    fun confidentialIsShownOnlyWhileItIsOn() {
        for (now in listOf(null, Mode.CONNECTED, Mode.OFFLINE)) assertEquals("$now", listOf(Mode.CONNECTED, Mode.OFFLINE), shownModes(now))
        assertEquals(Mode.entries.toList(), shownModes(Mode.CONFIDENTIAL))
        show(device = device("en"), fontScale = 1.0f, theme = "paper") { a, vm ->
            PrivacyScreen(Demo.state(level = "manage").copy(screen = Screen.Privacy), vm, a, openDrawer = {})
        }
        assertTrue(nodesWithText(activity.getString(R.string.mode_offline)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.mode_confidential)).isEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.mode_confidential_hint)).isEmpty())
    }

    /** The app's own counts in the Arabic interface are in Eastern Arabic digits: "in 3 days", "New: 2" */
    @Test
    fun arabicCountsAreInEasternArabicDigits() {
        val ar = java.util.Locale.forLanguageTag("ar")
        show(device = device("ar"), fontScale = 1.0f, theme = "paper") { _, vm ->
            DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {})
        }
        val inThree = Words.digits(activity.resources.getQuantityString(R.plurals.deadline_in_days, 3, 3), ar)
        assertTrue(inThree, inThree.contains('\u0663') && inThree.none { it in '0'..'9' })
        assertTrue(inThree, nodesWithText(inThree).isNotEmpty())
        close()
        show(device = device("ar"), fontScale = 1.0f, theme = "paper") { a, vm -> HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }
        val new = Words.digits(activity.getString(R.string.inbox_new, 2), ar)
        assertTrue(new, new.contains('\u0662') && new.none { it in '0'..'9' })
        assertTrue(new, nodesWithText(new).isNotEmpty())
    }

    /**
     * A German letter in the Arabic and Persian interface: its quote and its "sender · amount" line are left to right and
     * start on the left, so the full stop is at the end and the "·" between sender and amount (owner review, 8 Dec)
     */
    @Test
    fun letterTextKeepsItsOwnDirectionInRightToLeftCards() {
        for (language in listOf("ar", "fa")) {
            show(device = device(language), fontScale = 1.0f, theme = "doodle-night") { _, vm ->
                DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {})
            }
            for (tag in listOf("deadline-quote", "deadline-what")) {
                val nodes = compose.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes()
                assertTrue("$language $tag", nodes.isNotEmpty())
                nodes.forEach { n ->
                    val results = mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
                    n.config[androidx.compose.ui.semantics.SemanticsActions.GetTextLayoutResult].action?.invoke(results)
                    val r = results.single()
                    val text = r.layoutInput.text.text
                    assertEquals("$language $tag: $text", androidx.compose.ui.text.style.ResolvedTextDirection.Ltr, r.getParagraphDirection(0))
                    assertTrue("$language $tag starts on the left: $text", r.getLineLeft(0) < 2f)
                    if (tag == "deadline-what" && text.contains("EUR")) assertTrue(text, Regex("^[^\u00B7]+ \u00B7 [^\u00B7]*EUR$").matches(text))
                }
            }
            close()
        }
    }

    @Test
    fun theLanguageCanBeChosenInTheApp() {
        show { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
        compose.onNodeWithTag("language-picker", useUnmergedTree = true).assertExists()
        // the phone's language and the ten of the app
        assertEquals(1, compose.onAllNodesWithTag("language-system", useUnmergedTree = true).fetchSemanticsNodes().size)
        assertEquals(1, compose.onAllNodesWithTag("language-fa", useUnmergedTree = true).fetchSemanticsNodes().size)
        assertEquals(1, compose.onAllNodesWithTag("language-zh-CN", useUnmergedTree = true).fetchSemanticsNodes().size)
    }
}
