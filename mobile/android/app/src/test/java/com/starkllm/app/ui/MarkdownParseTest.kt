package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Test

class MarkdownParseTest {
    @Test
    fun anAnswerWithHeadingListAndCode() {
        val answer = """
            ## Jahresabrechnung
            Die **Nachzahlung** beträgt 52,40 Euro.

            - fällig am 15.12.2026
            - neuer Abschlag: 81,00 Euro
              - ab Januar
            1. Zahlen
            2) Prüfen
            > Zitat aus dem Brief
            ---
            ```
            812,40 - 760,00 = 52,40
            ```
        """.trimIndent()
        assertEquals(
            listOf(
                Block.Heading(2, "Jahresabrechnung"),
                Block.Paragraph("Die **Nachzahlung** beträgt 52,40 Euro."),
                Block.Item("•", "fällig am 15.12.2026", 0),
                Block.Item("•", "neuer Abschlag: 81,00 Euro", 0),
                Block.Item("•", "ab Januar", 1),
                Block.Item("1.", "Zahlen", 0),
                Block.Item("2.", "Prüfen", 0),
                Block.Quote("Zitat aus dem Brief"),
                Block.Rule,
                Block.Code("812,40 - 760,00 = 52,40"),
            ),
            parseMarkdown(answer),
        )
    }

    @Test
    fun linesOfAParagraphAreJoinedAndAnUnfinishedCodeBlockIsKept() {
        assertEquals(listOf(Block.Paragraph("eins zwei")), parseMarkdown("eins\nzwei"))
        // while the answer streams in, the closing ``` has not arrived yet
        assertEquals(listOf(Block.Paragraph("Rechnung:"), Block.Code("a = 1")), parseMarkdown("Rechnung:\n```\na = 1\n"))
    }

    @Test
    fun aTableWithItsColumns() {
        val table = "Fristen:\n| Brief | Betrag | Frist |\n|:--|--:|:-:|\n| **Stadtwerke** | 52,40 | 15.12.<br>2026 |\n| Amt | 81,00 |\nDanach."
        assertEquals(
            listOf(
                Block.Paragraph("Fristen:"),
                Block.Table(listOf("Brief", "Betrag", "Frist"), listOf(Block.Align.START, Block.Align.END, Block.Align.CENTER),
                    listOf(listOf("**Stadtwerke**", "52,40", "15.12.\n2026"), listOf("Amt", "81,00", ""))),
                Block.Paragraph("Danach."),
            ),
            parseMarkdown(table),
        )
    }

    @Test
    fun barsThatAreNoTableAndBarsInsideACell() {
        // no line of dashes under it, or one for another number of columns
        assertEquals(listOf(Block.Paragraph("a | b c | d")), parseMarkdown("a | b\nc | d"))
        assertEquals(1, parseMarkdown("| a | b |\n|---|").size)
        assertEquals("without bars at the ends", listOf(Block.Table(listOf("a", "b"), listOf(null, null), listOf(listOf("1", "2")))), parseMarkdown("a | b\n--- | ---\n1 | 2"))
        assertEquals(listOf(listOf("x|y", "`p | q`")), (parseMarkdown("|a|b|\n|-|-|\n| x\\|y | `p | q` |").single() as Block.Table).rows)
        assertEquals("in a code block it stays text", listOf(Block.Code("| a | b |\n|---|---|")), parseMarkdown("```\n| a | b |\n|---|---|\n```"))
        // while it streams in: the header with its line is a table already
        assertEquals(listOf(Block.Table(listOf("a", "b"), listOf(null, null), emptyList())), parseMarkdown("| a | b |\n|---|---|"))
        assertEquals("a rule is still a rule", listOf(Block.Paragraph("a"), Block.Rule), parseMarkdown("a\n---"))
    }

    @Test
    fun theWidthsOfTheColumns() {
        assertEquals("all fit", listOf(50, 100), columnWidths(listOf(50, 100), listOf(40, 60), room = 200, most = 120))
        assertEquals("only the long one wraps", listOf(50, 150), columnWidths(listOf(50, 900), listOf(50, 60), room = 200, most = 120))
        assertEquals("too many: wider than the room", listOf(90, 120, 130), columnWidths(listOf(90, 900, 130), listOf(90, 60, 130), room = 200, most = 120))
    }

    @Test
    fun theDirectionOfATable() {
        fun table(vararg cells: String) = Block.Table(cells.take(2), listOf(null, null), listOf(cells.drop(2)))
        assertEquals(true, tableRtl(table("\u0646\u0627\u0645\u0647", "\u0645\u0628\u0644\u063A", "Stadtwerke", "\u06F5\u06F2 \u06CC\u0648\u0631\u0648"), answerRtl = false))
        assertEquals(false, tableRtl(table("Brief", "Betrag", "\u0646\u0627\u0645\u0647", "52"), answerRtl = true))
        // an Arabic table about German letters: more Latin cells than Arabic ones, the columns begin on the right all the same
        val arabic = Block.Table(listOf("\u0627\u0644\u0645\u0631\u0633\u0644", "\u0627\u0644\u0645\u0628\u0644\u063A"), listOf(null, null),
            listOf(listOf("Stadtwerke GmbH", "52,40 EUR"), listOf("Telekom", "81 EUR"), listOf("Finanzamt", "12 EUR")))
        assertEquals(true, tableRtl(arabic, answerRtl = false))
        assertEquals("a name first, then Arabic", true, cellRtl("Stadtwerke \u062A\u0637\u0644\u0628 \u0627\u0644\u062F\u0641\u0639 \u0627\u0644\u0622\u0646", tableRtl = false))
        assertEquals(false, cellRtl("52,40 EUR", tableRtl = true))
        assertEquals("numbers only: as the answer", true, tableRtl(table("1", "2", "3", "4"), answerRtl = true))
    }
}
