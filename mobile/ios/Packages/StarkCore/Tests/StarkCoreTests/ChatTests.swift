import Foundation
import Testing
@testable import StarkCore

/// The Android app's MarkdownParseTest.kt and the source tests of PairingInfoTest.kt, plus the PC's chat JSON
struct ChatTests {
    @Test func anAnswerWithHeadingListAndCode() {
        let answer = """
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
            """
        #expect(parseMarkdown(answer) == [
            .heading(level: 2, text: "Jahresabrechnung"),
            .paragraph("Die **Nachzahlung** beträgt 52,40 Euro."),
            .item(marker: "•", text: "fällig am 15.12.2026", depth: 0),
            .item(marker: "•", text: "neuer Abschlag: 81,00 Euro", depth: 0),
            .item(marker: "•", text: "ab Januar", depth: 1),
            .item(marker: "1.", text: "Zahlen", depth: 0),
            .item(marker: "2.", text: "Prüfen", depth: 0),
            .quote("Zitat aus dem Brief"),
            .rule,
            .code("812,40 - 760,00 = 52,40"),
        ])
    }

    @Test func linesOfAParagraphAreJoinedAndAnUnfinishedCodeBlockIsKept() {
        #expect(parseMarkdown("eins\nzwei") == [.paragraph("eins zwei")])
        #expect(parseMarkdown("Rechnung:\n```\na = 1\n") == [.paragraph("Rechnung:"), .code("a = 1")])
    }

    @Test func stylesInsideALine() {
        #expect(parseInline("Die **Nachzahlung** ist *neu*: `x_1`") == [
            MarkdownSpan("Die "), MarkdownSpan("Nachzahlung", bold: true), MarkdownSpan(" ist "),
            MarkdownSpan("neu", italic: true), MarkdownSpan(": "), MarkdownSpan("x_1", code: true),
        ])
        // unfinished marks while the answer streams in, and marks inside words, stay as they are
        #expect(parseInline("Die **Nach") == [MarkdownSpan("Die **Nach")])
        #expect(parseInline("a_b_c 2 * 3") == [MarkdownSpan("a_b_c 2 * 3")])
        #expect(parseInline("[x](https://example.com)") == [MarkdownSpan("[x](https://example.com)")])
    }

    @Test func theSourceLineNamesTheDocuments() throws {
        let json = #"{"ws":["Effi Briest.pdf (Chunk 3)","books/Moby Dick.epub"],"kb":["Effi Briest.pdf (Chunk 12)"],"used":true,"unverified_quotes":["Call me Ishmael, said he."]}"#
        let s = try JSONDecoder().decode(AnswerSources.self, from: Data(json.utf8))
        #expect(s.documents.map(\.name) == ["Effi Briest.pdf", "Moby Dick.epub"])
        #expect(s.unverifiedQuotes == ["Call me Ishmael, said he."])
    }

    @Test func thePassagesOfTheDocumentsTheAnswerUsed() throws {
        let json = #"""
        {"ws":["letters/strom.pdf (Page 2)","notes.md (Chunk 3)"],"kb":["old.pdf"],"used":true,"evidence":[
          {"label":"strom.pdf (Page 2)","ui":"letters/strom.pdf (Page 2)","file":"strom.pdf","page":2,"passages":[" Zahlen Sie 52,40 EUR. ",7,"Zahlen Sie 52,40 EUR."]},
          {"label":"notes.md (Chunk 3)","passages":["Frist 15.12."]},
          {"label":"notes.md (Chunk 9)","passages":["searched, not used"]},
          {"label":"other.pdf","passages":["searched, not used"]},"odd",{"label":4}]}
        """#
        let s = try JSONDecoder().decode(AnswerSources.self, from: Data(json.utf8))
        #expect(s.documents.map(\.name) == ["strom.pdf (Page 2)", "notes.md", "old.pdf"])
        #expect(s.documents.map(\.passages) == [["Zahlen Sie 52,40 EUR."], ["Frist 15.12."], []])
        // an older PC sends none, a broken list costs nothing else
        for evidence in ["null", "{}", "\"x\""] {
            let old = try JSONDecoder().decode(AnswerSources.self, from: Data(#"{"ws":["a.pdf"],"evidence":\#(evidence)}"#.utf8))
            #expect(old.documents.map(\.name) == ["a.pdf"] && !old.hasPassages)
        }
    }

    /// two letters of the same name in two folders, or one in the workspace and one in the knowledge base
    @Test func twoDocumentsOfTheSameNameStayTwo() throws {
        let json = #"""
        {"ws":["bill.txt (Chunk 1)","bill.txt (Chunk 2)","bill.txt (Chunk 3)","bill.txt"],"kb":["bill.txt (Chunk 1)"],"evidence":[
          {"label":"bill.txt (Chunk 1)","scope":"ws","document_id":5,"passages":["power"]},
          {"label":"bill.txt (Chunk 2)","scope":"ws","document_id":8,"passages":["gas"]},
          {"label":"bill.txt (Chunk 3)","scope":"ws","document_id":5,"passages":["power, page 2"]},
          {"label":"bill.txt (Chunk 1)","scope":"kb","document_id":"5","passages":["water"]}]}
        """#
        let s = try JSONDecoder().decode(AnswerSources.self, from: Data(json.utf8))
        #expect(s.documents.map(\.name) == ["bill.txt", "bill.txt", "bill.txt"])
        #expect(s.documents.map(\.passages) == [["power", "power, page 2"], ["gas"], ["water"]])
        #expect(Set(s.documents.map(\.id)).count == 3)
    }

    /// the PC names the pictures the figures may come from; the line stands under the first answer about each
    @Test func figuresFromAPictureAreToldOnce() throws {
        func line(_ json: String, role: String = "assistant") throws -> ChatLine {
            ChatLine(role: role, text: "x", sources: try JSONDecoder().decode(AnswerSources.self, from: Data(json.utf8)))
        }
        let lines = try [#"{"photo_check":["a"]}"#, #"{"photo_check":["a"]}"#, #"{"photo_check":["a","b"]}"#, #"{"ws":["x.pdf"]}"#,
                         #"{"photo_check":"c"}"#, #"{"photo_check":[7,""," "]}"#, #"{"photo_check":null}"#].map { try line($0) }
        #expect(AnswerSources.photoCheckRows(lines) == [0, 2])
        #expect(AnswerSources.photoCheckRows(try [line(#"{"photo_check":["a"]}"#, role: "user"), line(#"{"photo_check":["a"]}"#)]) == [1])
        #expect(AnswerSources.photoCheckRows([]).isEmpty)
    }

    @Test(arguments: [("a.jpg (Image (OCR))", true), ("a.pdf (Page 2 (Vision))", true), ("a.jpg (OCR)", true),
                      ("a.pdf (Page 2)", false), ("OCR.pdf", false), ("a.pdf (Section 'What is (OCR)?')", false)])
    func aDocumentReadFromAPicture(label: String, picture: Bool) {
        #expect(AnswerSources(documents: ["b.pdf", label], unverifiedQuotes: []).fromPicture == picture)
    }

    @Test func theSummaryOfADocumentIsAPlaceOfItsOwn() {
        let label = SourceLabel("contract.pdf (summary of the whole document)")
        #expect(label.file == "contract.pdf" && label.place == .summary && label.how == nil)
    }

    @Test func aChatFromThePc() throws {
        let json = #"""
        {"chat_id":42,"title":"Strom","messages":[
          {"id":1,"role":"system","content":"x"},
          {"id":2,"role":"user","content":"Wann?","sources":null},
          {"id":3,"role":"assistant","content":"Am 15.12.","sources":{"ws":["strom.pdf (Page 2)",7]}},
          {"id":4,"role":"user","content":null},
          {"id":5,"role":"assistant","content":"?","sources":["odd"]}]}
        """#
        let chat = try JSONDecoder().decode(ChatSession.self, from: Data(json.utf8))
        #expect(chat.chatID == 42 && chat.title == "Strom")
        #expect(chat.lines == [
            ChatLine(role: "user", text: "Wann?", id: 2),
            ChatLine(role: "assistant", text: "Am 15.12.", sources: AnswerSources(documents: ["strom.pdf (Page 2)"], unverifiedQuotes: []), id: 3),
            ChatLine(role: "user", text: "", id: 4),
            ChatLine(role: "assistant", text: "?", id: 5),
        ])
    }

    @Test func anAnswerThatIsStillBeingWritten() throws {
        let json = #"""
        {"chat_id":12,"title":"x","generating":true,"answer_status":"generating","messages":[
          {"id":40,"role":"user","content":"?","timestamp":"t","feedback":null,"sources":null,"status":"complete"},
          {"id":null,"role":"assistant","content":"So f","timestamp":null,"feedback":null,"sources":null,"status":"generating"}]}
        """#
        let chat = try JSONDecoder().decode(ChatSession.self, from: Data(json.utf8))
        #expect(chat.generating && chat.answerStatus == "generating" && chat.finishesAnswers)
        #expect(chat.lines.last == ChatLine(role: "assistant", text: "So f", streaming: true))
        let ended = #"{"chat_id":1,"generating":false,"answer_status":null,"messages":[{"role":"assistant","content":"a","status":"stopped"},{"role":"assistant","content":"b","status":"error"}]}"#
        let lines = try JSONDecoder().decode(ChatSession.self, from: Data(ended.utf8)).lines
        #expect(lines[0].stopped && !lines[0].failed && lines[1].failed && !lines[1].stopped)
        let older = try JSONDecoder().decode(ChatSession.self, from: Data(#"{"chat_id":1,"messages":[]}"#.utf8))
        #expect(!older.finishesAnswers && !older.generating)
    }

    /// today's PC (2.8): the state stands only with the message, null for a whole answer
    @Test func howAnAnswerEnded() throws {
        func chat(_ last: String) throws -> ChatSession {
            try JSONDecoder().decode(ChatSession.self, from: Data(#"{"chat_id":1,"messages":[{"role":"user","content":"?","status":null}\#(last)]}"#.utf8))
        }
        func answer(_ status: String) throws -> ChatSession { try chat(#",{"role":"assistant","content":"So f","status":\#(status)}"#) }
        #expect(try answer("null").ending == .whole && answer("null").finishesAnswers)
        let cut = try answer(#""incomplete""#)
        #expect(cut.ending == .incomplete && cut.lines.last == ChatLine(role: "assistant", text: "So f", incomplete: true))
        #expect(try answer(#""stopped""#).ending == .stopped && answer(#""error""#).ending == .failed)
        let written = try answer(#""generating""#)
        #expect(written.generating && written.ending == .writing && written.lines.last?.streaming == true)
        #expect(try chat("").ending == .failed, "a question without an answer")
        #expect(try answer(#""something new""#).ending == .whole, "nothing is claimed about a state of a later PC")
    }

    @Test func thePlaceInASource() {
        #expect(SourceLabel("letter.pdf (Page 2 (OCR))") == label("letter.pdf", .page("2"), .ocr))
        #expect(SourceLabel("IMG_1.jpg (Image (Vision))") == label("IMG_1.jpg", .photo, .vision))
        #expect(SourceLabel("notes.md (Chunk 3)") == label("notes.md", .part("3"), nil))
        #expect(SourceLabel("talk.m4a (Time 00:01:05)") == label("talk.m4a", .time("00:01:05"), nil))
        #expect(SourceLabel("talk.pptx (Slide 3)") == label("talk.pptx", .slide("3"), nil))
        #expect(SourceLabel("costs.xlsx (Sheet 'Rent 2026' (chunk 2))") == label("costs.xlsx", .sheet("Rent 2026"), nil))
        #expect(SourceLabel("lease.docx (Section: 'Tenant's duties (old)' (chunk 1))") == label("lease.docx", .section("Tenant's duties (old)"), nil))
        #expect(SourceLabel("book.epub (Chapter: 'One')") == label("book.epub", .chapter("One"), nil))
        #expect(SourceLabel("a.pdf (Annex)") == label("a.pdf", .other("Annex"), nil))
        #expect(SourceLabel("Moby Dick") == label("Moby Dick", nil, nil))
    }

    @Test func theDirectionOfAnAnswer() {
        #expect(readsRightToLeft("## 1. \u{0633}\u{0644}\u{0627}\u{0645} StarkLLM"))
        #expect(!readsRightToLeft("StarkLLM \u{0633}"))
        #expect(!readsRightToLeft("12.10.2026"))
    }

    private func label(_ file: String, _ place: SourceLabel.Place?, _ how: SourceLabel.How?) -> SourceLabel {
        var l = SourceLabel(file)
        (l.place, l.how) = (place, how)
        return l
    }
}
