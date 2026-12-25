package com.starkllm.app.data

import org.junit.Assert.assertEquals
import org.junit.Test

class LettersTest {
    private fun summary(doc: RecentDocument, kind: String?, deadlines: List<Deadline>) = documentSummary(doc, kind, deadlines, java.util.Locale.GERMAN)

    @Test
    fun inPersianEachPartIsIsolatedSoItKeepsItsOrder() {
        val doc = RecentDocument(1, "Rechnung.pdf", workspaceId = 1, sender = "Stadtwerke", askedAmount = "10,00 EUR")
        assertEquals("\u2068Stadtwerke\u2069\u060C \u2068K\u2069\u060C \u2068" + com.starkllm.app.ui.Words.amount("10,00 EUR", java.util.Locale("fa")) + "\u2069",
            documentSummary(doc, "K", emptyList(), java.util.Locale("fa")))
        assertEquals("Stadtwerke · K · 10,00\u00A0EUR", documentSummary(doc, "K", emptyList(), java.util.Locale.GERMAN))
    }

    private val deadline = Deadline("a", "2026-11-20", amount = "52,40 EUR", filename = "Rechnung.pdf", workspaceId = 1, state = "overdue")

    @Test
    fun senderKindAndAmountWhenThePcReadThem() {
        val doc = RecentDocument(1, "Rechnung.pdf", workspaceId = 1, sender = "Stadtwerke", letterKind = "invoice", askedAmount = "10,00 EUR")
        assertEquals("Stadtwerke · Rechnung · 10,00\u00A0EUR", summary(doc, "Rechnung", listOf(deadline)))
    }

    @Test
    fun theAmountOfTheLettersDeadlineWhenTheLetterAsksForNone() {
        val doc = RecentDocument(1, "Rechnung.pdf", workspaceId = 1, sender = "Stadtwerke")
        assertEquals("Stadtwerke · 52,40\u00A0EUR", summary(doc, null, listOf(deadline)))
        // the same file name in another workspace is another letter
        assertEquals("Stadtwerke", summary(doc.copy(workspaceId = 2), null, listOf(deadline)))
    }

    @Test
    fun theLettersOwnAmountFromThePcBeforeTheDeadlines() {
        val doc = RecentDocument(1, "Rechnung.pdf", workspaceId = 1, sender = "Stadtwerke", letterAmount = "84,20 EUR")
        assertEquals("Stadtwerke · Rechnung · 84,20\u00A0EUR", summary(doc, "Rechnung", listOf(deadline)))
        // a suspicious letter's asked amount comes first, as before
        assertEquals("Stadtwerke · 10,00\u00A0EUR", summary(doc.copy(askedAmount = "10,00 EUR"), null, emptyList()))
    }

    @Test
    fun aScamShowsNoAmountAndGetsTheScamWarning() {
        val scam = RecentDocument(5, "Mahnung.pdf", workspaceId = 1, sender = "Global Debt Recovery Services", letterKind = "reminder",
            askedAmount = "148.90 GBP", suspicious = true)
        assertEquals("Global Debt Recovery Services · Mahnung", summary(scam, "Mahnung", listOf(deadline.copy(filename = "Mahnung.pdf"))))
        assertEquals(LetterWarning.SCAM, letterWarning(scam))
        // a scam with a note to AI is a scam
        assertEquals(LetterWarning.SCAM, letterWarning(scam.copy(aiNote = true)))
    }

    @Test
    fun aNoteToAiKeepsTheBillAndGetsTheCalmWarning() {
        val bill = RecentDocument(6, "Eaux.png", workspaceId = 1, sender = "Eaux", letterKind = "invoice", letterAmount = "63,40 EUR", aiNote = true)
        assertEquals("Eaux · Rechnung · 63,40\u00A0EUR", summary(bill, "Rechnung", emptyList()))
        assertEquals(LetterWarning.CHECK, letterWarning(bill))
        assertEquals(null, letterWarning(bill.copy(aiNote = false)))
    }

    @Test
    fun thePcsFlagsAreRead() {
        val text = """{"today":"2026-11-28","recent":[{"id":7,"filename":"m.pdf","suspicious":true,"ai_note":true,"asked_amount":"148.90 GBP"}]}"""
        val doc = json.decodeFromString(Home.serializer(), text).recent.single()
        assertEquals(true, doc.suspicious)
        assertEquals(true, doc.aiNote)
    }

    @Test
    fun theFileNameOnlyWithoutSenderAndKind() {
        assertEquals("IMG_1.jpg", summary(RecentDocument(3, "IMG_1.jpg"), null, emptyList()))
        assertEquals("Rechnung.pdf · 52,40\u00A0EUR", summary(RecentDocument(1, "Rechnung.pdf", workspaceId = 1, sender = " "), null, listOf(deadline)))
    }

    @Test
    fun theHomeOfThePcIsReadWithTheLetterFacts() {
        val text = """{"today":"2026-11-28","recent":[{"id":4,"scope":"ws","filename":"a.pdf","workspace":"Briefe","workspace_id":1,
            "added":"2026-11-27","sender":"Stadtwerke","letter_kind":"invoice","asked_amount":null,"letter_amount":"84,20 EUR","first_page":1}],"dates":[]}"""
        val doc = json.decodeFromString(Home.serializer(), text).recent.single()
        assertEquals("Stadtwerke", doc.sender)
        assertEquals("invoice", doc.letterKind)
        assertEquals(null, doc.askedAmount)
        assertEquals("84,20 EUR", doc.letterAmount)
    }

    @Test
    fun urgencyComesFromThePcsState() {
        fun u(state: String, done: Boolean = false) = urgencyOf(Deadline("k", "2026-11-28", state = state, done = done))
        assertEquals(Urgency.OVERDUE, u("overdue"))
        assertEquals(Urgency.THIS_WEEK, u("today"))
        assertEquals(Urgency.THIS_WEEK, u("soon"))
        assertEquals(Urgency.LATER, u("upcoming"))
        assertEquals(Urgency.DONE, u("overdue", done = true))
    }
}
