package com.starkllm.app.screens

import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import com.starkllm.app.Answered
import com.starkllm.app.R
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.Posture
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class HomeScreenTest : ScreenTest() {
    private fun home(state: com.starkllm.app.UiState = Demo.state(), device: String = FLIP5, fontScale: Float = 1.3f, posture: Posture = Posture()) =
        show(device = device, fontScale = fontScale, posture = posture) { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }

    @Test
    fun newDocumentsNameSenderKindAndAmountAndTheFileOnlyWithoutThem() {
        home()
        val invoice = activity.getString(R.string.kind_invoice)
        // the amount of the Stadtwerke letter comes from its deadline, the water bill's from the PC (letter_amount)
        compose.onNodeWithText("Stadtwerke Musterstadt · $invoice · 486,00\u00A0EUR").assertExists()
        compose.onNodeWithText("Sampleton Water Ltd · $invoice · 63,40\u00A0GBP").assertExists()
        compose.onNodeWithText("IMG_4711.jpg").assertExists()
        assertTrue(nodesWithText("Stadtwerke-Rechnung.pdf").isEmpty())
        screenshot("home")
    }

    /** Today (chat page F, owner 14 Dec 2026): one big New chat button at the bottom, no question field, no pencil */
    @Test
    fun todayHasOneBigNewChatButtonAndNoQuestionField() {
        var density = 1f
        show(device = FLIP5, fontScale = 1.3f) { a, vm ->
            val d = androidx.compose.ui.platform.LocalDensity.current
            androidx.compose.runtime.SideEffect { density = d.density }
            HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0)
        }
        val node = compose.onNodeWithTag("new-chat").assertIsDisplayed().fetchSemanticsNode()
        val button = node.boundsInRoot
        val tall = node.size.height.toFloat()
        // in dp of the app's own composition (it sets its density for the display zoom), not of the test rule's
        val minimum = 56 * density
        assertTrue("at least 56 dp high: $tall px of $minimum (seen: ${button.height})", tall >= minimum - 1)
        assertTrue("at the bottom half", button.top > activity.window.decorView.height / 2f)
        assertTrue(nodesWithText(activity.getString(R.string.new_chat)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.asks_in)).isNotEmpty())
        assertEquals(0, compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.EditableText)).fetchSemanticsNodes().size)
        assertEquals(1, compose.onAllNodesWithTag("new-chat").fetchSemanticsNodes().size)
        assertTrue(nodesWithText(activity.getString(R.string.home_title)).isNotEmpty())
    }

    @Test
    fun theNewChatButtonOpensAnEmptyChatInTheChosenWorkspace() {
        home()
        compose.onNodeWithTag("new-chat").performClick()
        // no workspaces in the view model of the test: the list of workspaces, as the drawer's button does
        assertTrue(vm.state.value.screen.let { it is com.starkllm.app.Screen.Chat || it == com.starkllm.app.Screen.Workspaces })
    }

    @Test
    fun recentChatsAreOnToday() {
        val recent = listOf(com.starkllm.app.data.RecentChat(Demo.workspace, com.starkllm.app.data.ChatSummary(7, "Steuerbescheid 2025")))
        home(Demo.state().copy(recent = recent))
        compose.onNodeWithTag("recent-chats").assertExists()
        assertTrue(nodesWithText("Steuerbescheid 2025").isNotEmpty())
    }

    @Test
    fun deadlinesSayHowUrgentTheyAreAndTakeTwoLinesAtTheOwnersTextSize() {
        home()
        assertEquals(3, compose.onAllNodesWithTag("deadline-row", useUnmergedTree = true).fetchSemanticsNodes().size)
        assertTrue(nodesWithText(activity.getString(R.string.deadline_overdue)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.deadline_today)).isNotEmpty())
        assertDeadlineRowsKeepDateAndAmount()
        val cut = cutTexts().filter { it.startsWith("document-row") }
        assertTrue("cut off at 130 %: $cut", cut.isEmpty())
    }

    /** every row: the date on its first line, sender · amount on the second; only a long sender may end with "…" */
    private fun assertDeadlineRowsKeepDateAndAmount() {
        val cut = cutTexts()
        assertTrue("date or amount cut: $cut", cut.none { it.startsWith("deadline-when") || it.startsWith("deadline-amount") })
        val whens = compose.onAllNodesWithTag("deadline-when", useUnmergedTree = true).fetchSemanticsNodes()
        val whos = compose.onAllNodesWithTag("deadline-who", useUnmergedTree = true).fetchSemanticsNodes()
        assertEquals(3, whens.size)
        whens.zip(whos).forEach { (w, s) -> assertTrue("sender on the line under the date", s.boundsInRoot.top >= w.boundsInRoot.bottom - 1) }
        assertTrue(nodesWithText("EUR").isNotEmpty())
    }

    @Test
    fun aLongSenderTakesTwoLinesAndALongAmountIsNeverCutAtTheLargestText() {
        // "b" (due today) is the first line of the card (#573: most pressing first)
        val long = Demo.deadlines.map { d ->
            if (d.key == "b") d.copy(sender = "Assicurazioni del Porto Società per Azioni – Ufficio Sinistri Nord", amount = "1.234.567,89 EUR") else d
        }
        home(Demo.state().copy(deadlines = long), device = FLIP5_LARGEST, fontScale = LARGEST_TEXT)
        screenshot("home-long-sender-largest-text")
        assertDeadlineRowsKeepDateAndAmount()
        assertTrue(nodesWithText("1.234.567,89\u00A0EUR").isNotEmpty())
        // the long sender gets a second line before it gives way (it was cut after one line on the phone)
        val who = compose.onAllNodesWithTag("deadline-who", useUnmergedTree = true).fetchSemanticsNodes().first()
        val when0 = compose.onAllNodesWithTag("deadline-when", useUnmergedTree = true).fetchSemanticsNodes().first()
        assertTrue("two lines for the sender", who.boundsInRoot.height > when0.boundsInRoot.height * 1.5f)
    }

    private val scamAndNote = Demo.home.copy(recent = listOf(
        com.starkllm.app.data.RecentDocument(5, "Mahnung.pdf", "Briefe", 1, sender = "Global Debt Recovery Services", letterKind = "reminder",
            askedAmount = "148.90 GBP", suspicious = true),
        com.starkllm.app.data.RecentDocument(6, "Eaux.png", "Briefe", 1, sender = "Eaux de Sampleton SA", letterKind = "invoice",
            letterAmount = "63,40 EUR", aiNote = true),
        Demo.home.recent[0],
    ))

    @Test
    fun aScamGetsTheRedTagAndNoAmount() {
        home(Demo.state().copy(home = scamAndNote))
        val reminder = activity.getString(R.string.kind_reminder)
        compose.onNodeWithTag("tag-scam", useUnmergedTree = true).assertExists()
        compose.onNodeWithText(activity.getString(R.string.tag_scam), useUnmergedTree = true).assertExists()
        compose.onNodeWithText("Global Debt Recovery Services · $reminder").assertExists()
        assertTrue("the scam's amount is not shown", nodesWithText("148.90").isEmpty())
        screenshot("home-scam-and-note")
    }

    @Test
    fun aNoteToAiGetsTheCalmTagAndKeepsItsAmount() {
        home(Demo.state().copy(home = scamAndNote))
        val invoice = activity.getString(R.string.kind_invoice)
        compose.onNodeWithTag("tag-check", useUnmergedTree = true).assertExists()
        compose.onNodeWithText(activity.getString(R.string.tag_check), useUnmergedTree = true).assertExists()
        compose.onNodeWithText("Eaux de Sampleton SA · $invoice · 63,40\u00A0EUR").assertExists()
        // one tag each: the ordinary letter has none
        assertEquals(1, compose.onAllNodesWithTag("tag-scam", useUnmergedTree = true).fetchSemanticsNodes().size)
        assertEquals(1, compose.onAllNodesWithTag("tag-check", useUnmergedTree = true).fetchSemanticsNodes().size)
    }

    @Test
    fun anOrdinaryLetterIsUnchanged() {
        home()
        compose.onNodeWithTag("tag-scam", useUnmergedTree = true).assertDoesNotExist()
        compose.onNodeWithTag("tag-check", useUnmergedTree = true).assertDoesNotExist()
        compose.onNodeWithText("Stadtwerke Musterstadt · ${activity.getString(R.string.kind_invoice)} · 486,00\u00A0EUR").assertExists()
    }

    @Test
    fun talkBackReadsWhatTheTagsMean() {
        home(Demo.state().copy(home = scamAndNote))
        compose.onNodeWithContentDescription(activity.getString(R.string.tag_scam_hint)).assertExists()
        compose.onNodeWithContentDescription(activity.getString(R.string.tag_check_hint)).assertExists()
        assertEveryTapTargetIsLabelled()
    }

    @Test
    fun aLargeButtonPhotographsALetter() {
        home()
        compose.onNodeWithTag("photo-letter").assertIsDisplayed().assertIsEnabled()
        compose.onNodeWithText(activity.getString(R.string.home_photo), useUnmergedTree = true).assertExists()
    }

    @Test
    fun thePhotoButtonIsOffWhenThePcAllowsOnlyQuestions() {
        home(Demo.state(level = "ask"))
        compose.onNodeWithTag("photo-letter").assertIsNotEnabled()
    }

    @Test
    fun waitingQuestionsAreShownWithCancelAndAnsweredOnesCanBeOpened() {
        home(Demo.state(online = false, queue = Demo.queue,
            answered = listOf(Answered("a1", Demo.workspace, 9, "Welche Frist nennt die Hausverwaltung?"))))
        compose.onNodeWithTag("queue").assertIsDisplayed()
        compose.onNodeWithText(Demo.queue[0].text).assertExists()
        assertEquals(2, compose.onAllNodes(SemanticsMatcher("cancel") { n ->
            n.config.getOrNull(SemanticsProperties.ContentDescription).orEmpty().contains(activity.getString(R.string.queue_cancel))
        }).fetchSemanticsNodes().size)
        assertTrue(nodesWithText(activity.getString(R.string.queue_open)).isNotEmpty())
        screenshot("home-queue")
    }

    @Test
    fun everyButtonHasALabelForTalkBack() {
        home(Demo.state(queue = Demo.queue, answered = listOf(Answered("a1", Demo.workspace, 9, "Frage"))))
        assertEveryTapTargetIsLabelled()
        compose.onNodeWithContentDescription(activity.getString(R.string.menu)).assertExists()
        compose.onNodeWithTag("new-chat").assertExists()
    }

    @Test
    fun theLargestTextAndDisplaySizeCutNoButtonOrHeading() {
        home(device = FLIP5_LARGEST, fontScale = LARGEST_TEXT)
        val cut = cutTexts()
        println("home, largest text and display size, cut texts: $cut")
        screenshot("home-largest-text")
        val important = listOf(R.string.home_photo, R.string.nav_deadlines, R.string.recent_documents, R.string.new_chat)
            .map { activity.getString(it) }
        assertTrue("cut: $cut", cut.none { c -> important.any { c.endsWith(": $it") } })
        assertTrue("headings cut: $cut", cut.none { it.startsWith("deadline-when") || it.startsWith("deadline-amount") })
        assertDeadlineRowsKeepDateAndAmount()
    }

    @Test
    fun halfFoldedTheCardsAreAboveTheFoldAndNewChatBelowIt() {
        // the Flip5 half folded: the fold across the middle of the screen
        val heightPx = (829 * 510 / 160f).toInt()
        val posture = Posture(tabletop = true, hingeTop = heightPx / 2 - 10, hingeBottom = heightPx / 2 + 10)
        home(posture = posture)
        val field = compose.onNodeWithTag("new-chat").fetchSemanticsNode()
        val photo = compose.onNodeWithTag("photo-letter").fetchSemanticsNode()
        val deadlines = nodesWithText(activity.getString(R.string.nav_deadlines)).first()
        assertTrue("New chat below the fold", field.boundsInWindow.top >= posture.hingeBottom)
        assertTrue("photo button below the fold", photo.boundsInWindow.top >= posture.hingeBottom)
        assertTrue("deadlines above the fold", deadlines.boundsInWindow.bottom <= posture.hingeTop)
        screenshot("home-flex-mode")
    }

    @Test
    fun theCoverScreenShowsTheHomeWithoutTheSubtitle() {
        home(device = COVER)
        assertTrue(nodesWithText(activity.getString(R.string.home_subtitle)).isEmpty())
        compose.onNodeWithTag("photo-letter").assertExists()
        assertEveryTapTargetIsLabelled()
        screenshot("home-cover-screen")
    }

    // ---- the notice ("The PC cannot be reached") and the date under it

    /** a window in which Today is longer than the screen, at the largest text */
    private val short = "pt-w339dp-h600dp-port-510dpi"
    private val unreachable = com.starkllm.app.Notice(com.starkllm.app.data.Problem.UNREACHABLE, again = {})

    private fun pageRange() = compose.onNodeWithTag("home-page").fetchSemanticsNode().config[SemanticsProperties.VerticalScrollAxisRange]
    private fun movePage(by: Float) {
        compose.onNodeWithTag("home-page").performSemanticsAction(androidx.compose.ui.semantics.SemanticsActions.ScrollBy) { it(0f, by) }
        compose.waitForIdle()
    }
    /** from the notice's lower edge to the date's upper edge, where they are laid out (not where they are clipped) */
    private fun fromNoticeToDate(): Float {
        val notice = compose.onNodeWithTag("notice", useUnmergedTree = true).fetchSemanticsNode()
        val date = compose.onNodeWithTag("today-date", useUnmergedTree = true).fetchSemanticsNode()
        return date.positionInRoot.y - (notice.positionInRoot.y + notice.size.height)
    }

    /** Flip5, Portuguese, 24 Dec 2026: the notice stood still above the page and covered half of the date under it */
    @Test
    fun theNoticeMovesWithThePageAndNeverCoversTheDate() {
        show(device = short, fontScale = LARGEST_TEXT) { a, vm -> HomeScreen(Demo.state(online = false).copy(notice = unreachable), vm, a, openDrawer = {}, focusAsk = 0) }
        assertTrue("the page is longer than the window", pageRange().maxValue() > 0f)
        val before = fromNoticeToDate()
        assertTrue("the date is under the notice: $before", before > 0f)
        movePage(40f)
        assertTrue("the page was moved", pageRange().value() > 0f)
        assertEquals(before, fromNoticeToDate(), 0.5f)
        screenshot("home-notice-moved")
    }

    @Test
    fun aNewNoticeIsShownFromTheTopOfThePage() {
        var state by androidx.compose.runtime.mutableStateOf(Demo.state())
        show(device = short, fontScale = LARGEST_TEXT) { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }
        movePage(300f)
        assertTrue("the page was moved", pageRange().value() > 0f)
        state = state.copy(notice = unreachable)
        compose.waitForIdle()
        assertEquals(0f, pageRange().value(), 0.5f)
        compose.onNodeWithTag("notice", useUnmergedTree = true).assertIsDisplayed()
        assertTrue(fromNoticeToDate() > 0f)
    }
}
