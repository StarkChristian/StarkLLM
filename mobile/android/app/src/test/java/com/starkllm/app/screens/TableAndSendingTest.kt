package com.starkllm.app.screens

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.starkllm.app.R
import com.starkllm.app.data.ChatLine
import com.starkllm.app.ui.Answer
import com.starkllm.app.ui.PairScreen
import com.starkllm.app.ui.SendingLine
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Tables of an answer, the line of a document on its way, and pairing without the camera, also at the largest text */
class TableAndSendingTest : ScreenTest() {
    private val german = "Hier die Fristen:\n\n| Brief | Betrag | Frist |\n|---|---:|---|\n| **Stadtwerke** | 52,40 EUR | 15.12.2026 |\n" +
        "| Hausverwaltung | 1.204,00 EUR | zahlbar bis zum Ende des Monats Januar |\n\nSonst nichts."
    // "letter | amount | deadline"; "the water company | 52.40 euros | by 15 December"
    private val persian = "| \u0646\u0627\u0645\u0647 | \u0645\u0628\u0644\u063A | \u0645\u0647\u0644\u062A |\n|---|---|---|\n" +
        "| \u0634\u0631\u06A9\u062A \u0622\u0628 | \u06F5\u06F2\u066B\u06F4\u06F0 \u06CC\u0648\u0631\u0648 | \u062A\u0627 \u06F1\u06F5 \u062F\u0633\u0627\u0645\u0628\u0631 |\n" +
        "| Stadtwerke GmbH | \u06F8\u06F1 \u06CC\u0648\u0631\u0648 | \u062A\u0627 \u067E\u0627\u06CC\u0627\u0646 \u0645\u0627\u0647 \u0698\u0627\u0646\u0648\u06CC\u0647 |"

    // an Arabic table with German senders, amounts and a mixed sentence:
    // "sender | amount | date | note"; "Stadtwerke asks for payment before 15.12.2026 to IBAN DE00"
    private val arabic = "\u0647\u0630\u0647 \u0627\u0644\u0641\u0648\u0627\u062A\u064A\u0631:\n\n" +
        "| \u0627\u0644\u0645\u0631\u0633\u0644 | \u0627\u0644\u0645\u0628\u0644\u063A | \u0627\u0644\u0645\u0648\u0639\u062F | \u0645\u0644\u0627\u062D\u0638\u0629 |\n|---|---|---|---|\n" +
        "| Stadtwerke GmbH | 52,40 EUR | 15.12.2026 | Stadtwerke \u062A\u0637\u0644\u0628 \u0627\u0644\u062F\u0641\u0639 \u0642\u0628\u0644 15.12.2026 |\n" +
        "| Telekom | \u0668\u0661 \u064A\u0648\u0631\u0648 | 03.01.2027 | \u0627\u0644\u0639\u0642\u062F \u0631\u0642\u0645 AB-4711 |\n| Finanzamt | -12,00 EUR | - | ELSTER |"

    private fun answer(device: String, size: Float, text: String) =
        show(device, size) { _, _ ->
            CompositionLocalProvider(LocalContentColor provides MaterialTheme.colorScheme.onBackground) {
                Column(Modifier.verticalScroll(rememberScrollState())) { Answer(ChatLine("assistant", text)) }
            }
        }

    private fun cell(row: Int, column: Int): SemanticsNode =
        compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.CollectionItemInfo), useUnmergedTree = true).fetchSemanticsNodes().single {
            it.config[SemanticsProperties.CollectionItemInfo].let { c -> c.rowIndex == row && c.columnIndex == column }
        }

    @Test
    fun aTableIsATableAndNotLinesWithBars() {
        answer(FLIP5, 1.0f, german)
        screenshot("table-de")
        assertTrue("no bars or dashes", nodesWithText("|").isEmpty() && nodesWithText("---").isEmpty())
        assertTrue("bold in a cell", nodesWithText("Stadtwerke").isNotEmpty() && nodesWithText("**").isEmpty())
        // a grid: one column stands under the other, one row beside the other
        for (c in 0..2) for (r in 1..2) assertEquals(cell(0, c).positionInRoot.x, cell(r, c).positionInRoot.x, 1f)
        for (r in 0..2) for (c in 1..2) assertEquals(cell(r, 0).positionInRoot.y, cell(r, c).positionInRoot.y, 1f)
        assertTrue("left to right", cell(0, 0).positionInRoot.x < cell(0, 2).positionInRoot.x)
        assertTrue("under each other", cell(0, 0).positionInRoot.y < cell(1, 0).positionInRoot.y && cell(1, 0).positionInRoot.y < cell(2, 0).positionInRoot.y)
        assertTrue("the text around it", nodesWithText("Hier die Fristen").isNotEmpty() && nodesWithText("Sonst nichts").isNotEmpty())
    }

    @Test
    fun aPersianTableRunsFromTheRight() {
        // also in a German interface: the table goes by its own words
        for (device in listOf(FLIP5, FLIP5.replaceFirst("de-", "fa-"))) {
            answer(device, 1.0f, persian)
            screenshot("table-fa-in-${device.take(2)}")
            assertTrue(device, cell(0, 0).positionInRoot.x > cell(0, 2).positionInRoot.x)
            close()
        }
        answer(FLIP5.replaceFirst("de-", "fa-"), 1.0f, german)
        assertTrue("a German table in Persian", cell(0, 0).positionInRoot.x < cell(0, 2).positionInRoot.x)
    }

    @Test
    fun anArabicTableWithLatinNamesAndAmountsRunsFromTheRight() {
        for ((device, size) in listOf(FLIP5.replaceFirst("de-", "ar-") to 1.0f, FLIP5 to 1.0f, FLIP5_LARGEST.replaceFirst("de-", "ar-") to LARGEST_TEXT)) {
            answer(device, size, arabic)
            screenshot("table-arabic-${device.take(2)}-${if (size > 1f) "largest" else "normal"}")
            for (r in 0..3) for (c in 0..2) assertTrue("$device $r $c", cell(r, c).positionInRoot.x > cell(r, c + 1).positionInRoot.x)
            assertEquals(device, emptyList<String>(), cutTexts().filter { it.startsWith("answer-table") })
            close()
        }
    }

    @Test
    fun atTheLargestTextNoCellIsCutAndTheTableMovesSideways() {
        for ((name, text) in listOf("de" to german, "fa" to persian)) {
            answer(FLIP5_LARGEST.replaceFirst("de-", "$name-"), LARGEST_TEXT, text)
            screenshot("table-largest-$name")
            assertEquals(name, emptyList<String>(), cutTexts().filter { it.startsWith("answer-table") })
            close()
        }
        // many columns: wider than the screen, so it can be moved
        answer(FLIP5_LARGEST, LARGEST_TEXT, "| Vorname | Nachname | Geburtsort | Staatsangeh\u00F6rigkeit | Familienstand |\n|-|-|-|-|-|\n| Anna | Beispiel | Musterstadt | deutsch | ledig |")
        screenshot("table-wide")
        val sideways = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.HorizontalScrollAxisRange)).fetchSemanticsNodes().single()
        assertTrue(sideways.config[SemanticsProperties.HorizontalScrollAxisRange].maxValue() > 0f)
        assertNotNull(sideways.config[SemanticsActions.ScrollBy])
    }

    @Test
    fun aDocumentOnItsWaySaysHowFarItIsAndCanBeCancelled() {
        for ((device, size) in listOf(FLIP5 to 1.0f, FLIP5_LARGEST.replaceFirst("de-", "fa-") to LARGEST_TEXT, FLIP5_LARGEST.replaceFirst("de-", "ar-") to LARGEST_TEXT)) {
            show(device, size) { _, vm -> SendingLine(Demo.state().copy(uploading = true, uploadPart = 0.42f), vm) }
            screenshot("sending-${device.take(2)}")
            val percent = mapOf("de" to "42", "fa" to "\u06F4\u06F2", "ar" to "\u0664\u0662").getValue(device.take(2))
            assertTrue(device, nodesWithText(percent).isNotEmpty())
            assertEquals(device, emptyList<String>(), cutTexts())
            compose.onNodeWithText(activity.getString(R.string.cancel)).performClick()
            assertEveryTapTargetIsLabelled()
            close()
        }
        // the PC has all of it: nothing to cancel any more
        show(FLIP5, 1.0f) { _, vm -> SendingLine(Demo.state().copy(uploading = true, uploadPart = 1f), vm) }
        assertTrue(nodesWithText(activity.getString(R.string.cancel)).isEmpty())
    }

    @Test
    fun pairingWithoutTheCameraIsWholeAtTheLargestText() {
        for (language in listOf("de", "fa", "ar")) {
            show(FLIP5_LARGEST.replaceFirst("de-", "$language-"), LARGEST_TEXT) { _, vm -> PairScreen(Demo.state().copy(link = null), vm) }
            compose.onNodeWithText(activity.getString(R.string.paste_link)).performScrollTo()
            screenshot("pair-other-ways-$language")
            assertEquals(language, emptyList<String>(), cutTexts().filter { it.startsWith("other-ways") })
            assertEveryTapTargetIsLabelled()
            compose.onNodeWithTag("other-ways").assertExists()
            close()
        }
    }
}
