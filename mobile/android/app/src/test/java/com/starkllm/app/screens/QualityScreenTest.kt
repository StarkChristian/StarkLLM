package com.starkllm.app.screens

import androidx.compose.ui.test.onNodeWithTag
import android.content.Context
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityManager
import androidx.compose.material3.Text
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.starkllm.app.Notice
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.PairingInfo
import com.starkllm.app.data.Problem
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.GuideScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.IntroScreen
import com.starkllm.app.ui.LockScreen
import com.starkllm.app.ui.PairScreen
import com.starkllm.app.ui.SettingsScreen
import com.starkllm.app.ui.ThisPcScreen
import com.starkllm.app.ui.readableSource
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.robolectric.Shadows.shadowOf

/** Large text, a phone held sideways, TalkBack and a busy PC */
class QualityScreenTest : ScreenTest() {
    private val landscape = "de-w829dp-h339dp-land-510dpi"
    private val info = PairingInfo(pcName = "Demo-PC", addresses = listOf("192.168.0.10", "10.0.0.4"), port = 8443, fingerprint = "demo", code = "demo")

    private fun noCutText(name: String) {
        screenshot("large-$name")
        val cut = cutTexts().filterNot { c -> OWN_LIMIT.any { c.contains(it) } }
        assertTrue("$name: $cut", cut.isEmpty())
    }

    private fun each(check: (String, String) -> Unit) {
        for (language in listOf("de", "fa", "it")) check(language, FLIP5_LARGEST.replaceFirst("de-", "$language-"))
    }

    @Test
    fun pairingAtTheLargestText() = each { l, device ->
        show(device = device, fontScale = LARGEST_TEXT) { _, vm -> PairScreen(Demo.state().copy(screen = Screen.Pair, link = null), vm) }
        noCutText("pair-$l")
    }

    @Test
    fun confirmingThePcAtTheLargestText() = each { l, device ->
        show(device = device, fontScale = LARGEST_TEXT) { _, vm -> PairScreen(Demo.state().copy(screen = Screen.Pair, link = null, scanned = info), vm) }
        noCutText("confirm-$l")
    }

    @Test
    fun introAtTheLargestText() = each { l, device ->
        show(device = device, fontScale = LARGEST_TEXT) { _, _ -> IntroScreen {} }
        noCutText("intro-$l")
    }

    @Test
    fun thisPcSettingsAndGuideAtTheLargestText() = each { l, device ->
        show(device = device, fontScale = LARGEST_TEXT) { a, vm -> ThisPcScreen(Demo.state(level = "manage").copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
        noCutText("pc-$l")
        close()
        show(device = device, fontScale = LARGEST_TEXT) { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
        noCutText("settings-$l")
        close()
        show(device = device, fontScale = LARGEST_TEXT) { _, _ -> GuideScreen(openDrawer = {}) }
        noCutText("guide-$l")
    }

    @Test
    fun lockAtTheLargestTextAndSideways() {
        show(device = FLIP5_LARGEST, fontScale = LARGEST_TEXT) { a, _ -> LockScreen(a) {} }
        noCutText("lock")
        close()
        show(device = landscape, fontScale = LARGEST_TEXT) { a, _ -> LockScreen(a) {} }
        noCutText("lock-landscape")
    }

    @Test
    fun theUnlockButtonsTextIsWholeInEveryLanguage() = each { l, device ->
        show(device = device, fontScale = LARGEST_TEXT) { a, _ -> LockScreen(a) {} }
        noCutText("lock-$l")
    }

    // ---- sideways

    private fun heightAboveField(): Float {
        val field = compose.onAllNodes(hasSetTextAction()).fetchSemanticsNodes().single().boundsInRoot
        return field.top / activity.resources.displayMetrics.density
    }

    @Test
    fun sidewaysTheHomeScreenHasRoomForItsContent() {
        show(device = landscape) { a, vm -> HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }
        screenshot("landscape-home")
        // sideways there is no room for the big New chat bar: the pencil in the top bar, the workspace beside it
        compose.onNodeWithTag("new-chat").assertExists()
        assertTrue("the workspace is still chosen", nodesWithText(Demo.workspace.name).isNotEmpty())
    }

    @Test
    fun sidewaysANoticeLeavesRoom() {
        val state = Demo.state().copy(notice = Notice(Problem.SENT))
        show(device = landscape, fontScale = LARGEST_TEXT) { a, vm -> ChatScreen(state.copy(screen = Demo.chat, lines = Demo.chatLines), vm, Demo.chat, a) }
        screenshot("landscape-notice")
        val lines = compose.onAllNodesWithText(Demo.chatLines.first().text).fetchSemanticsNodes()
        assertTrue("the chat is still seen", lines.isNotEmpty() || Demo.chatLines.isEmpty() || heightAboveField() > 200)
    }

    @Test
    fun sidewaysPairingScrolls() {
        show(device = landscape) { _, vm -> PairScreen(Demo.state().copy(screen = Screen.Pair, link = null, scanned = info), vm) }
        screenshot("landscape-confirm")
        assertTrue(cutTexts().isEmpty())
        close()
        show(device = landscape) { _, _ -> IntroScreen {} }
        screenshot("landscape-intro")
        assertTrue(cutTexts().isEmpty())
    }

    // ---- TalkBack

    private fun announced(): List<String> =
        shadowOf(activity.getSystemService(Context.ACCESSIBILITY_SERVICE) as AccessibilityManager).sentAccessibilityEvents
            .filter { @Suppress("DEPRECATION") (it.eventType == AccessibilityEvent.TYPE_ANNOUNCEMENT) }.map { it.text.joinToString("") }

    @Test
    fun aNoticeIsSaidAloud() {
        val app = androidx.test.core.app.ApplicationProvider.getApplicationContext<Context>()
        shadowOf(app.getSystemService(Context.ACCESSIBILITY_SERVICE) as AccessibilityManager).setEnabled(true)
        show { a, vm -> HomeScreen(Demo.state().copy(notice = Notice(Problem.NO_SPACE)), vm, a, openDrawer = {}, focusAsk = 0) }
        assertEquals(listOf(activity.getString(R.string.upload_no_space)), announced())
    }

    // ---- too many wrong tries from this phone (429 try-later)

    @Test
    fun tooManyWrongTriesSaysSoAndHowLongItLasts() {
        val state = Demo.state().copy(hello = null, tooManyTries = true, notice = Notice(Problem.TOO_MANY_TRIES))
        show { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }
        val message = activity.getString(R.string.error_too_many_tries)
        assertTrue("the wait is named", message.contains("10"))
        compose.onNodeWithText(message).assertExists()
        assertTrue("not the engine's words", nodesWithText(activity.getString(R.string.pc_engine_down)).isEmpty() &&
            nodesWithText(activity.getString(R.string.pc_engine_down_short)).isEmpty())
        screenshot("too-many-tries")
        assertEveryTapTargetIsLabelled()
    }

    // ---- a busy PC

    @Test
    fun aBusyPcOffersTryAgainAndKeepsWhatIsShown() {
        var tried = 0
        val state = Demo.state().copy(silent = true, notice = Notice(Problem.NO_ANSWER, again = { tried++ }))
        show { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }
        compose.onNodeWithText(activity.getString(R.string.error_no_answer)).assertExists()
        assertTrue(nodesWithText(activity.getString(R.string.connection_busy)).isNotEmpty())
        assertEquals("the deadlines stay", 3, compose.onAllNodesWithTag("deadline-row", useUnmergedTree = true).fetchSemanticsNodes().size)
        screenshot("busy-pc")
        assertEveryTapTargetIsLabelled()
        compose.onNodeWithText(activity.getString(R.string.try_again)).performClick()
        assertEquals(1, tried)
    }

    @Test
    fun noTryAgainWithoutARead() {
        show { a, vm -> HomeScreen(Demo.state().copy(notice = Notice(Problem.SENT)), vm, a, openDrawer = {}, focusAsk = 0) }
        assertTrue(nodesWithText(activity.getString(R.string.try_again)).isEmpty())
    }

    // ---- Persian and Arabic

    @Test
    fun theSourceLineIsInTheDigitsAndWithTheCommaOfTheLanguage() {
        for ((language, page, comma) in listOf(Triple("fa", "\u06F1\u06F2", "\u060C"), Triple("de", "12", ","))) {
            show(device = FLIP5.replaceFirst("de-", "$language-")) { _, _ -> Text(readableSource("letter.pdf (Page 12 (OCR))")) }
            val line = activity.getString(R.string.src_page, page) + comma
            assertTrue("$language: $line", nodesWithText(line).isNotEmpty())
            close()
        }
    }

    /** the places the PC names in English (backend rag_service.py, citations.py) are said in the app's language */
    @Test
    fun everyPlaceOfASourceIsInTheLanguageOfTheApp() {
        val places = mapOf("Slide 3" to R.string.src_slide, "Section: 'ABC' (chunk 2)" to R.string.src_section, "Section: 'ABC' Chunk 2" to R.string.src_section,
            "Chapter: 'ABC' (chunk 4)" to R.string.src_chapter, "Chapter: 'ABC'" to R.string.src_chapter, "Sheet 'ABC' (chunk 1)" to R.string.src_sheet)
        for (language in listOf("en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa", "pt", "ru", "hi", "in")) {
            show(device = FLIP5.replaceFirst("de-", "$language-"), fontScale = 1.0f) { _, _ ->
                androidx.compose.foundation.layout.Column { places.keys.forEach { Text(readableSource("plan.pptx ($it)")) } }
            }
            assertTrue("$language: chunk", nodesWithText("hunk").isEmpty())
            for ((place, text) in places) {
                val words = activity.getString(text, "|").substringBefore("|").trim()
                assertTrue("$language: $place", nodesWithText(words).isNotEmpty())
                if (language != "en") assertTrue("$language: $place is not English", words != activity.createConfigurationContext(
                    android.content.res.Configuration(activity.resources.configuration).apply { setLocale(java.util.Locale.ENGLISH) }).getString(text, "|").substringBefore("|").trim() || language == "fr" || (language in setOf("pt", "in") && text == R.string.src_slide))
            }
            close()
        }
    }

    /** "brief.pdf · Seite 2, aus dem Bild …" at the owner's font size (phone test of #708) */
    @Test
    fun aSourceChipIsNotCut() {
        val sources = com.starkllm.app.data.AnswerSources(listOf("brief.pdf (Page 2 (OCR))", "foto.jpg (Image (Vision))"), emptyList())
        for (language in listOf("de", "fa")) {
            val state = Demo.state().copy(screen = Demo.chat, lines = listOf(ChatLine("user", "Wann?"), ChatLine("assistant", "Morgen.", sources = sources)))
            show(device = FLIP5.replaceFirst("de-", "$language-"), fontScale = 1.3f) { a, vm -> ChatScreen(state, vm, Demo.chat, a) }
            assertTrue(language, nodesWithText(activity.getString(R.string.src_vision)).isNotEmpty())
            assertTrue("$language: ${cutTexts()}", cutTexts().none { "brief.pdf" in it || "foto.jpg" in it })
            close()
        }
    }

    /** one word for the phone and one for the offline state in German (phone test of #708: "Handy" beside "Telefon") */
    @Test
    fun germanTextsUseOneWordForThePhone() {
        val texts = java.io.File("src/main/res/values-de/strings.xml").readText()
        for (word in listOf("Handy", "Komplett offline")) assertTrue(word, word !in texts)
    }

    @Test
    fun theNamesThePcGivesAChatByItselfAreInTheLanguageOfTheApp() {
        for (language in listOf("de", "zh", "fa")) {
            show(device = FLIP5.replaceFirst("de-", "$language-"), fontScale = 1.0f) { _, _ ->
                androidx.compose.foundation.layout.Column { listOf("New Chat", "Untitled Chat", "Image", "Rent 2026").forEach { Text(com.starkllm.app.ui.chatTitle(it)) } }
            }
            assertEquals(language, 2, nodesWithText(activity.getString(R.string.new_chat)).size)
            assertEquals(language, 1, nodesWithText(activity.getString(R.string.src_photo)).size)
            assertTrue("what a person wrote stays", nodesWithText("Rent 2026").isNotEmpty())
            for (english in listOf("New Chat", "Untitled Chat", "Image")) assertTrue("$language: $english", nodesWithText(english).isEmpty())
            close()
        }
    }

    @Test
    fun aGermanAnswerInThePersianInterfaceIsLeftToRight() {
        val german = "Die Frist ist der 29.11.2026."
        val state = Demo.state().copy(screen = Demo.chat, lines = listOf(ChatLine("user", "Wann?"), ChatLine("assistant", german)))
        show(device = FLIP5.replaceFirst("de-", "fa-")) { a, vm -> ChatScreen(state, vm, Demo.chat, a) }
        screenshot("fa-german-answer")
        val n = nodesWithText(german).first()
        val results = mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
        n.config[androidx.compose.ui.semantics.SemanticsActions.GetTextLayoutResult].action?.invoke(results)
        assertEquals(androidx.compose.ui.text.style.ResolvedTextDirection.Ltr, results.first().getParagraphDirection(0))
    }

    @Test
    fun anAddressListInPersianAndArabicOnTheConfirmScreen() {
        show(device = FLIP5.replaceFirst("de-", "fa-")) { _, vm -> PairScreen(Demo.state().copy(screen = Screen.Pair, link = null, scanned = info), vm) }
        screenshot("fa-confirm")
        assertTrue(nodesWithText("\u2066192.168.0.10\u2069").isNotEmpty())
    }

    // ---- an answer that is not whole

    @Test
    fun anAnswerThatIsNotWholeSaysSo() {
        val notes = mapOf<String?, Int?>(null to null, "complete" to null, "stopped" to R.string.answer_stopped, "error" to R.string.answer_failed,
            "incomplete" to R.string.answer_incomplete, "generating" to R.string.answer_sent_waiting, "something-new" to null)
        for ((status, text) in notes) {
            val state = Demo.state().copy(screen = Demo.chat, lines = listOf(ChatLine("user", "Wann?"), ChatLine("assistant", "Die Frist", status = status)))
            show { a, vm -> ChatScreen(state, vm, Demo.chat, a) }
            val seen = notes.values.filterNotNull().distinct().filter { nodesWithText(activity.getString(it)).isNotEmpty() }
            assertEquals("$status", listOfNotNull(text), seen)
            close()
        }
    }

    @Test
    fun homeDoesNotCallABrokenOffAnswerAnswered() {
        val w = com.starkllm.app.data.Workspace(1, "Briefe")
        for ((status, text) in mapOf(null to R.string.queue_answered, "stopped" to R.string.answer_stopped, "error" to R.string.answer_failed,
            "incomplete" to R.string.answer_incomplete, "generating" to R.string.answer_sent_waiting)) {
            val state = Demo.state(answered = listOf(com.starkllm.app.Answered("a", w, 7, "Wann?", status)))
            show { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }
            assertTrue("$status", nodesWithText(activity.getString(text)).isNotEmpty())
            if (status != null) assertTrue("$status", nodesWithText(activity.getString(R.string.queue_answered)).isEmpty())
            close()
        }
    }

    @Test
    fun aQuestionHasNoSuchNote() {
        val state = Demo.state().copy(screen = Demo.chat, lines = listOf(ChatLine("user", "Wann?", status = "incomplete")))
        show { a, vm -> ChatScreen(state, vm, Demo.chat, a) }
        assertTrue(nodesWithText(activity.getString(R.string.answer_incomplete)).isEmpty())
    }

    private companion object {
        /** one line by design, with "…": names and addresses */
        val OWN_LIMIT = listOf("Demo-PC", "192.168.0.10")
    }
}
