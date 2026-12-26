import Foundation
import Testing
@testable import StarkCore

/// "Report this answer": what the PC sends with a chat, and the limits it counts in code points
struct AnswerReportTests {
    private func lines(_ message: String) throws -> [ChatLine] {
        try JSONDecoder().decode(ChatSession.self, from: Data(#"{"chat_id":42,"title":"Bill","messages":[\#(message)]}"#.utf8)).lines
    }

    @Test func aReportedAnswerIsShownAsReported() throws {
        let line = try #require(try lines(#"{"id":7,"role":"assistant","content":"52 euros","report":{"reason":"wrong","note":"It was 25","at":"2026-12-26T10:00:00+00:00"}}"#).first)
        #expect(line.id == 7 && line.reported)
        #expect(line.report == AnswerReport(reason: "wrong", note: "It was 25"))
        let none = try #require(try lines(#"{"id":7,"role":"assistant","content":"52 euros","report":{"reason":"other","note":null,"at":"x"}}"#).first)
        #expect(none.report == AnswerReport(reason: "other") && none.report?.note == nil)
    }

    /// an older PC sends neither; something odd in them must not cost the chat
    @Test(arguments: ["", #","report":null"#, #","report":"x""#, #","report":5"#, #","report":{}"#, #","id":"seven""#])
    func aChatIsReadWithoutThem(extra: String) throws {
        let line = try #require(try lines(#"{"role":"assistant","content":"52 euros"\#(extra)}"#).first)
        #expect(line.text == "52 euros" && line.id == nil && line.report == nil && !line.reported)
    }

    @Test func aPCThatKeepsReportsSaysSo() throws {
        func hello(_ json: String) throws -> Hello { try JSONDecoder().decode(Hello.self, from: Data(json.utf8)) }
        #expect(try hello(#"{"features":["web_search","answer_reports"]}"#).keepsReports)
        #expect(try !hello(#"{"features":["web_search"]}"#).keepsReports && !hello("{}").keepsReports)
    }

    @Test func aNoteIsCutWhereThePCCounts() {
        let full = String(repeating: "a", count: 500)
        #expect(AnswerReport.cut(full) == full && AnswerReport.cut(full + "b") == full)
        // one code point outside the BMP is whole; of a family of 7 the first 3 fit, as on Android
        let family = "\u{1F468}\u{200D}\u{1F469}\u{200D}\u{1F467}\u{200D}\u{1F466}", start = String(repeating: "a", count: 497)
        #expect(AnswerReport.cut(String(repeating: "\u{1F600}", count: 600)) == String(repeating: "\u{1F600}", count: 500))
        #expect(Array(AnswerReport.cut(start + family).unicodeScalars) == Array((start + "\u{1F468}\u{200D}\u{1F469}").unicodeScalars))
        #expect(AnswerReport.cut(String(repeating: "\u{0915}\u{094D}\u{0937}\u{093F}", count: 500)).unicodeScalars.count == 500)
        #expect(AnswerReport.cut("ab", limit: 1) == "a" && AnswerReport.cut("").isEmpty)
    }

    @Test func anEmptyNoteIsNoNote() throws {
        for note in [nil, "", " \n "] {
            let json = String(decoding: try JSONEncoder().encode(AnswerReport(reason: "wrong", note: note)), as: UTF8.self)
            #expect(json == #"{"reason":"wrong"}"#)
        }
        #expect(AnswerReport(reason: "wrong", note: " late \n").note == "late")
    }
}
