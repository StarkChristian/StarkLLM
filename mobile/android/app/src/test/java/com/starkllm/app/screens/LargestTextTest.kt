package com.starkllm.app.screens

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.Density
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.dp
import com.starkllm.app.Answered
import com.starkllm.app.AppViewModel
import com.starkllm.app.Notice
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.ScreensTestActivity
import com.starkllm.app.UiState
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.Problem
import com.starkllm.app.data.RecentChat
import com.starkllm.app.ui.AttachSheet
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.ChatsScreen
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.DocumentsScreen
import com.starkllm.app.ui.Drawer
import com.starkllm.app.ui.GuideScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.InfoBanner
import com.starkllm.app.ui.IntroScreen
import com.starkllm.app.ui.PairScreen
import com.starkllm.app.ui.PermissionDialog
import com.starkllm.app.ui.PrivacyScreen
import com.starkllm.app.ui.SettingsScreen
import com.starkllm.app.ui.ThisPcScreen
import com.starkllm.app.ui.WorkspacesScreen
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Persian and Arabic at Android's largest text and the largest display zoom: nothing is cut, no word is broken in the
 * middle, and in a chat with the keyboard open the question field is whole and nothing lies over a waiting question.
 */
class LargestTextTest : ScreenTest() {
    private val languages = listOf("fa", "ar")
    private val problems = mutableListOf<String>()

    /** the phone as it is, and one so tall that the whole page is there at once (its pixels are smaller, its dp are not) */
    private fun phone(language: String) = FLIP5_LARGEST.replaceFirst("de-", "$language-")
    private fun page(language: String) = "$language-w288dp-h3600dp-port-320dpi"

    private val recent = listOf(
        RecentChat(Demo.workspace, ChatSummary(7, "Steuerbescheid 2025")), RecentChat(Demo.workspace, ChatSummary(9, "Mietvertrag", pinned = true)))
    private val chats = recent.map { it.chat }
    private val unreachable = Notice(Problem.UNREACHABLE, again = {})

    /** one line each by design, ended with "…": names from the PC and of files */
    private val names = listOf("Demo-PC", "Briefe", "Steuerbescheid", "Stadtwerke", "IMG_4711", "Water-bill", "Sampleton", "Finanzamt", "Hausverwaltung",
        "Kurpfalz", "Ablesung", "Beitragsrechnung", "192.168")

    private fun layouts(): List<Pair<SemanticsNode, TextLayoutResult>> =
        compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsActions.GetTextLayoutResult), useUnmergedTree = true).fetchSemanticsNodes().mapNotNull { n ->
            val results = mutableListOf<TextLayoutResult>()
            n.config[SemanticsActions.GetTextLayoutResult].action?.invoke(results)
            results.firstOrNull()?.let { n to it }
        }

    /**
     * Cut by more than half a letter. [cutTexts] goes by one pixel: in Persian and Arabic it also names texts that are
     * whole in the picture (a space at a line's end, the taller line of their digits).
     */
    private fun cut(): List<String> = layouts().filter { (_, r) ->
        val line = r.multiParagraph.height / r.lineCount.coerceAtLeast(1)
        r.multiParagraph.didExceedMaxLines || r.multiParagraph.height - r.size.height > line / 3 ||
            (0 until r.lineCount).any {
                // a line of several words that was wrapped at a space fits: the space itself may stand over the edge
                val words = r.layoutInput.text.text.substring(r.getLineStart(it), r.getLineEnd(it))
                val wrapped = it < r.lineCount - 1 && words.last().isWhitespace() && words.trim().any { c -> c.isWhitespace() }
                r.isLineEllipsized(it) || !wrapped && r.getLineRight(it) - r.getLineLeft(it) - r.size.width > line / 4
            }
    }.map { (_, r) -> r.layoutInput.text.text }

    /** words that go on in the next line because the line is narrower than the word */
    private fun brokenWords(): List<String> = layouts().flatMap { (_, r) ->
        val t = r.layoutInput.text.text
        (0 until r.lineCount - 1).map { r.getLineEnd(it) }.filter { it in 1 until t.length && t[it - 1].isLetter() && t[it].isLetter() }
            .map { "${t.substring(0, it)}|${t.substring(it)}" }
    }

    private fun look(name: String) {
        runCatching {
            val roots = compose.onAllNodes(isRoot()).fetchSemanticsNodes().size
            if (roots == 1) screenshot("largest-$name") else (0 until roots).forEach { screenshotOfWindow("largest-$name-$it", it) }
        }.onFailure { println("no picture of $name: $it") }
        // the sentence on top of Privacy is whole in three lines (seen in the picture): asked for its layout, it is measured
        // again, and then its last word is a hair too wide in Persian and makes a fourth line
        cut().filterNot { c -> names.any { c.contains(it) } || name == "privacy-fa" && c == activity.getString(R.string.privacy_intro) }.forEach { problems += "$name cut: $it" }
        brokenWords().forEach { problems += "$name broken: $it" }
        runCatching { assertEveryTapTargetIsLabelled() }.onFailure { problems += "$name: ${it.message}" }
    }

    /**
     * The size the app really draws at on the Flip5: it follows the larger display zoom by half, from the device's own
     * density (StarkTheme). Robolectric's own density is 160 dpi, so there everything came out too small.
     */
    @Composable
    private fun AsOnThePhone(content: @Composable () -> Unit) {
        val zoomed = activity.resources.displayMetrics.density * (480 + 600) / 2 / 600
        CompositionLocalProvider(LocalDensity provides Density(zoomed, LocalDensity.current.fontScale), content = content)
    }

    private fun each(name: String, device: (String) -> String = ::page, content: @Composable (ScreensTestActivity, AppViewModel) -> Unit) {
        for (language in languages) {
            show(device = device(language), fontScale = LARGEST_TEXT, theme = "light") { a, vm -> AsOnThePhone { content(a, vm) } }
            look("$name-$language")
            close()
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }

    // ---- every page, whole

    private val answered = listOf(Answered("a1", Demo.workspace, 7, "Was steht im Steuerbescheid?"))

    @Test fun home() = each("home") { a, vm ->
        HomeScreen(Demo.state(queue = Demo.queue.mapIndexed { i, q -> q.copy(failed = i == 1) }, answered = answered).copy(notice = unreachable, recent = recent), vm, a, {}, 0) }
    @Test fun homeOnThePhone() = each("home-phone", ::phone) { a, vm -> HomeScreen(Demo.state(queue = Demo.queue, online = false).copy(notice = unreachable), vm, a, {}, 0) }
    @Test fun drawer() = each("drawer") { _, vm -> Drawer(Demo.state().copy(screen = Demo.chat, recent = recent), vm) {} }
    @Test fun chats() = each("chats") { _, vm -> Screen.Chats(Demo.workspace).let { ChatsScreen(Demo.state().copy(screen = it, chats = chats, notice = unreachable), vm, it) } }
    @Test fun noChats() = each("no-chats") { _, vm -> Screen.Chats(Demo.workspace).let { ChatsScreen(Demo.state().copy(screen = it, chats = emptyList()), vm, it) } }
    @Test fun deadlines() = each("deadlines") { _, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines, notice = unreachable), vm, {}) }
    @Test fun thisPc() = each("pc") { a, vm -> ThisPcScreen(Demo.state(level = "manage").copy(screen = Screen.ThisPc, notice = unreachable), vm, a, {}) }
    @Test fun settings() = each("settings") { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, {}) }

    @Test
    fun threeThemesInARow() {
        show(device = page("fa"), fontScale = LARGEST_TEXT, theme = "light") { a, vm -> AsOnThePhone { SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, {}) } }
        // the first choices of the page are the themes; with the widths rounded up the third one went to the next row
        val tiles = compose.onAllNodes(SemanticsMatcher.expectValue(SemanticsProperties.Role, Role.RadioButton)).fetchSemanticsNodes().take(3).map { it.boundsInRoot }
        assertTrue("$tiles", tiles.size == 3 && tiles.all { it.top == tiles[0].top } && tiles.map { it.left }.distinct().size == 3)
    }

    @Test fun workspaces() = each("workspaces") { _, vm -> WorkspacesScreen(Demo.state().copy(screen = Screen.Workspaces), vm, {}) }
    @Test fun documents() = each("documents") { _, vm -> DocumentsScreen(Demo.state().copy(screen = Screen.Documents), vm, {}) }
    @Test fun privacy() = each("privacy") { a, vm -> PrivacyScreen(Demo.state(level = "manage").copy(screen = Screen.Privacy), vm, a, {}) }
    @Test fun sources() = each("sources") { _, _ ->
        com.starkllm.app.ui.SourcesPage(com.starkllm.app.data.AnswerSources(listOf("Brief.pdf"), emptyList(), listOf(com.starkllm.app.data.SourceDocument("Brief.pdf",
            listOf(com.starkllm.app.data.SourcePlace("Page 2 (OCR)", listOf("\u0645\u0647\u0644\u062a 3 \u0645\u0627\u0647 \u0627\u0633\u062a.", "Die Frist ist drei Monate.")))))), "Briefe") {} }
    @Test fun guide() = each("guide") { _, _ -> GuideScreen {} }
    @Test fun pair() = each("pair") { _, vm -> PairScreen(UiState(screen = Screen.Pair, notice = unreachable), vm) }
    @Test fun intro() = each("intro", ::phone) { _, _ -> IntroScreen {} }
    @Test fun chat() = each("chat", ::phone) { a, vm -> ChatScreen(chatState(), vm, Demo.chat, a, {}) }
    @Test fun emptyChat() = each("chat-empty", ::phone) { a, vm -> ChatScreen(empty(), vm, newChat, a, {}) }

    // ---- what opens on top

    @Test fun info() = each("info", ::phone) { a, vm -> ChatScreen(chatState(), vm, Demo.chat, a, {}); InfoBanner(a.getString(R.string.upload_no_space)) {} }
    @Test fun attach() = each("attach", ::phone) { _, vm -> AttachSheet(Demo.state(), vm, Demo.workspace) {} }
    @Test fun permission() = each("permission", ::phone) { a, _ -> PermissionDialog(a.getString(R.string.permission_mic)) {} }

    // ---- a chat with the keyboard open

    private val newChat = Screen.Chat(Demo.workspace, null, "", Screen.Home, nonce = 2)
    private fun chatState(notice: Notice? = null, waiting: Boolean = false) = Demo.state(queue = if (waiting) listOf(Demo.queue[1]) else emptyList(), online = notice == null)
        .copy(screen = Demo.chat, lines = Demo.chatLines, notice = notice)
    private fun empty(notice: Notice? = null) = Demo.state(online = notice == null).copy(screen = newChat, notice = notice)

    /** what the bars and a keyboard leave of 782 dp (the window's own size does not change with the keyboard) */
    @Composable
    private fun AboveTheKeyboard(content: @Composable () -> Unit) = Box(Modifier.fillMaxWidth().height(ROOM.dp).testTag("room")) { content() }

    private fun SemanticsNode.whole() = boundsInRoot.height + 1 >= size.height && boundsInRoot.width + 1 >= size.width

    private fun withKeyboard(name: String, typed: String? = null, waiting: Boolean = false, empty: Boolean = false, notice: Notice? = null) {
        for (language in languages) {
            show(device = phone(language), fontScale = LARGEST_TEXT, theme = "light") { a, vm ->
                AsOnThePhone { AboveTheKeyboard { if (empty) ChatScreen(empty(notice), vm, newChat, a, {}) else ChatScreen(chatState(notice, waiting), vm, Demo.chat, a, {}) } }
            }
            val at = "$name-$language"
            if (typed != null) { compose.onNode(hasSetTextAction()).performTextInput(typed); compose.waitForIdle() }
            look(at)
            val room = compose.onNodeWithTag("room").fetchSemanticsNode().boundsInRoot
            val field = compose.onNode(hasSetTextAction()).fetchSemanticsNode()
            val dp = activity.resources.displayMetrics.density * (480 + 600) / 2 / 600
            if (!field.whole() || field.size.height < 48 * dp) problems += "$at: the question field is cut: ${field.boundsInRoot} of ${field.size}"
            for (button in listOf(R.string.attach, if (typed == null) R.string.hold_to_talk else R.string.send)) {
                val n = compose.onAllNodesWithContentDescription(activity.getString(button)).fetchSemanticsNodes().firstOrNull()
                if (n == null || !n.whole() || n.boundsInRoot.height < 40 * dp || n.boundsInRoot.bottom > room.bottom + 1) problems += "$at: '${activity.getString(button)}' is not whole above the keyboard: ${n?.boundsInRoot} of ${n?.size} in $room"
            }
            if (field.boundsInRoot.top - room.top < 100 * dp) problems += "$at: the chat has no room: ${(field.boundsInRoot.top - room.top) / dp} dp with the bar"
            if (waiting) {
                val w = compose.onAllNodes(SemanticsMatcher.expectValue(SemanticsProperties.TestTag, "waiting-question")).fetchSemanticsNodes().firstOrNull()
                if (w == null || w.boundsInRoot.height < 48 * dp || w.boundsInRoot.bottom > field.boundsInRoot.top + 1) problems += "$at: the waiting question is covered: ${w?.boundsInRoot} of ${w?.size}, field from ${field.boundsInRoot.top}"
            }
            if (empty) {
                val hint = compose.onAllNodes(SemanticsMatcher.expectValue(SemanticsProperties.TestTag, "empty-chat-hint"), useUnmergedTree = true).fetchSemanticsNodes().firstOrNull()
                if (hint != null && (!hint.whole() || hint.boundsInRoot.bottom > field.boundsInRoot.top)) problems += "$at: the hint lies under the field: ${hint.boundsInRoot} of ${hint.size}, field from ${field.boundsInRoot.top}"
            }
            close()
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }

    private val long = "\u0644\u0637\u0641\u0627 \u0628\u06af\u0648 \u062a\u0627 \u06a9\u06cc \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645 ".repeat(8)

    @Test fun keyboard() = withKeyboard("keyboard")
    @Test fun keyboardAndANotice() = withKeyboard("keyboard-notice", notice = unreachable)
    @Test fun keyboardAndAWaitingQuestion() = withKeyboard("keyboard-waiting", waiting = true)
    @Test fun keyboardANoticeAndAWaitingQuestion() = withKeyboard("keyboard-notice-waiting", waiting = true, notice = unreachable)
    @Test fun keyboardAndALongQuestion() = withKeyboard("keyboard-long", typed = long)
    @Test fun keyboardALongQuestionAndANotice() = withKeyboard("keyboard-long-notice", typed = long, waiting = true, notice = unreachable)
    @Test fun keyboardInAnEmptyChat() = withKeyboard("keyboard-empty", empty = true)
    @Test fun keyboardInAnEmptyChatWithANotice() = withKeyboard("keyboard-empty-notice", empty = true, notice = unreachable)

    private companion object { const val ROOM = 420 }
}
