import Foundation
import Testing
@testable import StarkCore

/// The Android app's LettersTest.kt, with the same inputs and results
struct LetterTests {
    private let german = Locale(identifier: "de_DE")

    private func doc(_ more: String) throws -> RecentDocument {
        try JSONDecoder().decode(RecentDocument.self, from: Data(#"{"id":1,"filename":"Rechnung.pdf","workspace_id":1\#(more)}"#.utf8))
    }

    private func deadlines(_ file: String = "Rechnung.pdf") throws -> [Deadline] {
        try JSONDecoder().decode([Deadline].self, from: Data(#"[{"key":"a","date":"2026-11-20","amount":"52,40 EUR","filename":"\#(file)","workspace_id":1,"state":"overdue"}]"#.utf8))
    }

    @Test func senderKindAndAmountWhenThePcReadThem() throws {
        let d = try doc(#","sender":"Stadtwerke","letter_kind":"invoice","asked_amount":"10,00 EUR""#)
        #expect(Bidi.plain(d.summary(kind: "Rechnung", deadlines: try deadlines(), locale: german)) == "Stadtwerke · Rechnung · 10,00\u{00A0}EUR")
    }

    @Test func theAmountOfTheLettersDeadlineWhenTheLetterAsksForNone() throws {
        var d = try doc(#","sender":"Stadtwerke""#)
        #expect(Bidi.plain(d.summary(kind: nil, deadlines: try deadlines(), locale: german)) == "Stadtwerke · 52,40\u{00A0}EUR")
        d.workspaceID = 2
        #expect(Bidi.plain(d.summary(kind: nil, deadlines: try deadlines(), locale: german)) == "Stadtwerke", "the same file name in another workspace")
    }

    @Test func theLettersOwnAmountBeforeTheDeadlines() throws {
        var d = try doc(#","sender":"Stadtwerke","letter_amount":"84,20 EUR""#)
        #expect(Bidi.plain(d.summary(kind: "Rechnung", deadlines: try deadlines(), locale: german)) == "Stadtwerke · Rechnung · 84,20\u{00A0}EUR")
        d.askedAmount = "10,00 EUR"
        #expect(Bidi.plain(d.summary(kind: nil, deadlines: [], locale: german)) == "Stadtwerke · 10,00\u{00A0}EUR")
    }

    @Test func aScamShowsNoAmountAndGetsTheScamWarning() throws {
        var d = try doc(#","sender":"Global Debt Recovery Services","letter_kind":"reminder","asked_amount":"148.90 GBP","letter_amount":"148.90 GBP","suspicious":true"#)
        #expect(Bidi.plain(d.summary(kind: "Mahnung", deadlines: try deadlines(), locale: german)) == "Global Debt Recovery Services · Mahnung")
        #expect(d.warning == .scam)
        d.aiNote = true
        #expect(d.warning == .scam, "a scam with a note to AI is a scam")
    }

    @Test func aNoteToAiKeepsTheBillAndGetsTheCalmWarning() throws {
        var d = try doc(#","sender":"Eaux","letter_kind":"invoice","letter_amount":"63,40 EUR","ai_note":true"#)
        #expect(Bidi.plain(d.summary(kind: "Rechnung", deadlines: [], locale: german)) == "Eaux · Rechnung · 63,40\u{00A0}EUR" && d.warning == .check)
        d.aiNote = false
        #expect(d.warning == nil)
    }

    @Test func theFileNameOnlyWithoutSenderAndKind() throws {
        #expect(Bidi.plain(try doc("").summary(kind: nil, deadlines: [], locale: german)) == "Rechnung.pdf")
        #expect(Bidi.plain(try doc(#","sender":" ""#).summary(kind: nil, deadlines: try deadlines(), locale: german)) == "Rechnung.pdf · 52,40\u{00A0}EUR")
    }

    @Test func aRowThatCannotBeReadIsSkippedAndTheOthersStay() throws {
        let home = try JSONDecoder().decode(Home.self, from: Data(#"""
        {"today":"t","recent":[{"id":1,"filename":"a.pdf","suspicious":true},{"filename":"no id"},"odd",null,[1],{"id":"x"},
        {"id":2,"filename":["b"]},{"id":3,"filename":"c.pdf","ai_note":true}]}
        """#.utf8))
        #expect(home.recent.map(\.id) == [1, 3] && home.recent.map(\.warning) == [.scam, .check])
        #expect(try JSONDecoder().decode(Home.self, from: Data(#"{"recent":null}"#.utf8)).recent.isEmpty)
    }

    @Test func aFlagThatIsNeitherTrueNorFalseWarns() throws {
        for odd in ["1", "0", #""yes""#, #""""#, "{}", "[]", "0.5"] {
            #expect(try doc(#","suspicious":\#(odd)"#).warning == .scam, "\(odd)")
            #expect(try doc(#","ai_note":\#(odd)"#).warning == .check, "\(odd)")
        }
        for unset in ["false", "null"] {
            #expect(try doc(#","suspicious":\#(unset),"ai_note":\#(unset)"#).warning == nil)
        }
        #expect(Bidi.plain(try doc(#","suspicious":"high","letter_amount":"9 EUR""#).summary(kind: nil, deadlines: [], locale: german)) == "Rechnung.pdf", "and no amount")
    }

    @Test func aPcWithoutFlagsAndANewerPcWithOthers() throws {
        #expect(try doc("").warning == nil)
        let newer = try JSONDecoder().decode(Home.self, from: Data(#"{"today":"t","recent":[{"id":1,"filename":"a.pdf","warning":"phishing","tags":["x"],"letter_kind":"hologram"},{"id":2,"filename":"b.pdf","suspicious":true}]}"#.utf8))
        #expect(newer.recent.map(\.warning) == [nil, .scam], "an unknown tag hides neither the document nor the next one's warning")
        #expect(!letterKinds.contains("hologram") && letterKinds.count == 19)
    }
}
