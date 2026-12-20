package com.starkllm.app.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** The documents behind an answer, from what the PC saves with it (backend: chat_pipeline/citations.py) */
class AnswerSourcesTest {
    private fun read(text: String) = AnswerSources.from(json.parseToJsonElement(text))

    private fun evidence(label: String, file: String, passages: String, id: Int = 1, scope: String = "ws") =
        """{"label":"$label","ui":"$label","file":"$file","page":2,"scope":"$scope","document_id":$id,"passages":$passages}"""

    @Test
    fun onlyTheDocumentsTheAnswerUsedWithTheirPassages() {
        val s = read("""{"ws":["miete.pdf (Page 2 (OCR))","miete.pdf (Page 5)"],"kb":["regeln.md (Chunk 3)"],"searched":{"ws":["strom.pdf (Page 1)"]},"used":true,"evidence":[
            ${evidence("strom.pdf (Page 1)", "strom.pdf", "[\"Abschlag 80 Euro\"]", 9)},
            ${evidence("miete.pdf (Page 2 (OCR))", "miete.pdf", "[\"Die Frist\\nist drei Monate.\",\" \"]")},
            ${evidence("miete.pdf (Page 5)", "miete.pdf", "[\"Kaution\"]")},
            ${evidence("regeln.md (Chunk 3)", "regeln.md", "[\"Regel\"]", 4, "kb")}]}""")
        assertEquals(listOf(
            SourceDocument("miete.pdf", listOf(SourcePlace("Page 2 (OCR)", listOf("Die Frist\nist drei Monate.")), SourcePlace("Page 5", listOf("Kaution")))),
            SourceDocument("regeln.md", listOf(SourcePlace("Chunk 3", listOf("Regel")))),
        ), s.used)
        assertTrue(s.hasPassages)
        assertFalse("found but not used", s.toString().contains("Abschlag"))
    }

    @Test
    fun anOlderPcGivesNamesAndPlaces() {
        val s = read("""{"ws":["docs/miete.pdf (Page 2)","docs/miete.pdf (Page 5)","notiz.txt"],"kb":[]}""")
        assertEquals(listOf(SourceDocument("miete.pdf", listOf(SourcePlace("Page 2"), SourcePlace("Page 5"))), SourceDocument("notiz.txt", listOf(SourcePlace(null)))), s.used)
        assertFalse(s.hasPassages)
    }

    @Test
    fun aDocumentWithoutEvidenceIsNotMissing() {
        // the PC read a summary of the whole document, and passages of another one
        val s = read("""{"ws":["ganz.pdf","miete.pdf","miete.pdf (Page 2)"],"evidence":[${evidence("miete.pdf (Page 2)", "miete.pdf", "[\"Frist\"]")}]}""")
        assertEquals(listOf("ganz.pdf", "miete.pdf"), s.used.map { it.name })
        assertEquals(listOf("Frist"), s.used[1].places.flatMap { it.passages })
    }

    @Test
    fun twoDocumentsOfOneNameStayTwo() {
        val s = read("""{"ws":["brief.pdf (Page 1)"],"kb":["brief.pdf (Page 2)"],"evidence":[
            ${evidence("brief.pdf (Page 1)", "brief.pdf", "[\"A\"]", 1)}, ${evidence("brief.pdf (Page 2)", "brief.pdf", "[\"B\"]", 1, "kb")}]}""")
        assertEquals(listOf("A", "B"), s.used.map { it.places.single().passages.single() })
    }

    @Test
    fun aNameWithBracketsOrWithoutAnEndingAndAHeadingWithASlash() {
        val s = read("""{"ws":["Notizen (alt) (Chunk 2)","plan.docx (Section: 'Strom/Gas' Chunk 1)"],"evidence":[${evidence("Notizen (alt) (Chunk 2)", "Notizen (alt)", "[\"x\"]")}]}""")
        assertEquals(listOf("Notizen (alt)" to "Chunk 2", "plan.docx" to "Section: 'Strom/Gas' Chunk 1"), s.used.map { it.name to it.places.single().locator })
        assertEquals("the chip names the file", "plan.docx (Section: 'Strom/Gas' Chunk 1)", s.documents[1])
    }

    @Test
    fun theLineAboutAPictureStandsAtItsFirstAnswer() {
        fun answer(vararg pictures: String) = ChatLine("assistant", "x", read("""{"photo_check":[${pictures.joinToString(",") { "\"$it\"" }}]}"""))
        val q = ChatLine("user", "?")
        val lines = listOf(q, answer(), q, answer("ws:5"), q, answer("ws:5"), q, answer("ws:5", "image:ab"), q, answer("image:ab"), q, answer("ws:7", "ws:8"), q, answer("ws:8"))
        assertEquals(setOf(3, 7, 11), AnswerSources.photoCheckRows(lines))
        assertEquals(emptySet<Int>(), AnswerSources.photoCheckRows(emptyList()))
        for (odd in listOf("{}", """{"photo_check":null}""", """{"photo_check":"ws:5"}""", """{"photo_check":[" ",{}]}""")) assertEquals(odd, emptyList<String>(), read(odd).photoCheck)
    }

    @Test
    fun aSourceReadFromAPicture() {
        for (label in listOf("bill.jpg (Image (OCR))", "scan.pdf (Page 2 (Vision))", "bill.jpg (OCR)")) assertTrue(label, read("""{"ws":["$label"]}""").fromPicture)
        for (label in listOf("brief.pdf (Page 2)", "OCR.pdf", "notiz.txt", "plan.docx (Section: 'OCR' Chunk 1)")) assertFalse(label, read("""{"ws":["$label"]}""").fromPicture)
    }

    @Test
    fun whatIsNotAsExpectedDoesNoHarm() {
        for (odd in listOf("[]", "\"x\"", "{}", """{"ws":null,"evidence":7}""", """{"ws":[" "],"evidence":[null,3,{"label":{}}]}""")) {
            assertEquals(odd, emptyList<SourceDocument>(), read(odd).used)
        }
        val s = read("""{"ws":["a.pdf (Page 1)"],"evidence":[{"label":"a.pdf (Page 1)","passages":"no list"},5]}""")
        assertEquals(listOf(SourceDocument("a.pdf", listOf(SourcePlace("Page 1")))), s.used)
    }
}
