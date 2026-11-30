import Foundation
import Testing
@testable import StarkCore

/// The Android app's LettersTest.kt, with the same inputs and results
struct LetterTests {
    private func doc(_ more: String) throws -> RecentDocument {
        try JSONDecoder().decode(RecentDocument.self, from: Data(#"{"id":1,"filename":"Rechnung.pdf","workspace_id":1\#(more)}"#.utf8))
    }

    private func deadlines(_ file: String = "Rechnung.pdf") throws -> [Deadline] {
        try JSONDecoder().decode([Deadline].self, from: Data(#"[{"key":"a","date":"2026-11-20","amount":"52,40 EUR","filename":"\#(file)","workspace_id":1,"state":"overdue"}]"#.utf8))
    }

    @Test func senderKindAndAmountWhenThePcReadThem() throws {
        let d = try doc(#","sender":"Stadtwerke","letter_kind":"invoice","asked_amount":"10,00 EUR""#)
        #expect(d.summary(kind: "Rechnung", deadlines: try deadlines()) == "Stadtwerke · Rechnung · 10,00 EUR")
    }

    @Test func theAmountOfTheLettersDeadlineWhenTheLetterAsksForNone() throws {
        var d = try doc(#","sender":"Stadtwerke""#)
        #expect(d.summary(kind: nil, deadlines: try deadlines()) == "Stadtwerke · 52,40 EUR")
        d.workspaceID = 2
        #expect(d.summary(kind: nil, deadlines: try deadlines()) == "Stadtwerke", "the same file name in another workspace")
    }

    @Test func theLettersOwnAmountBeforeTheDeadlines() throws {
        var d = try doc(#","sender":"Stadtwerke","letter_amount":"84,20 EUR""#)
        #expect(d.summary(kind: "Rechnung", deadlines: try deadlines()) == "Stadtwerke · Rechnung · 84,20 EUR")
        d.askedAmount = "10,00 EUR"
        #expect(d.summary(kind: nil, deadlines: []) == "Stadtwerke · 10,00 EUR")
    }

    @Test func aScamShowsNoAmountAndGetsTheScamWarning() throws {
        var d = try doc(#","sender":"Global Debt Recovery Services","letter_kind":"reminder","asked_amount":"148.90 GBP","letter_amount":"148.90 GBP","suspicious":true"#)
        #expect(d.summary(kind: "Mahnung", deadlines: try deadlines()) == "Global Debt Recovery Services · Mahnung")
        #expect(d.warning == .scam)
        d.aiNote = true
        #expect(d.warning == .scam, "a scam with a note to AI is a scam")
    }

    @Test func aNoteToAiKeepsTheBillAndGetsTheCalmWarning() throws {
        var d = try doc(#","sender":"Eaux","letter_kind":"invoice","letter_amount":"63,40 EUR","ai_note":true"#)
        #expect(d.summary(kind: "Rechnung", deadlines: []) == "Eaux · Rechnung · 63,40 EUR" && d.warning == .check)
        d.aiNote = false
        #expect(d.warning == nil)
    }

    @Test func theFileNameOnlyWithoutSenderAndKind() throws {
        #expect(try doc("").summary(kind: nil, deadlines: []) == "Rechnung.pdf")
        #expect(try doc(#","sender":" ""#).summary(kind: nil, deadlines: try deadlines()) == "Rechnung.pdf · 52,40 EUR")
    }

    @Test func aPcWithoutFlagsAndANewerPcWithOthers() throws {
        #expect(try doc("").warning == nil)
        let newer = try JSONDecoder().decode(Home.self, from: Data(#"{"today":"t","recent":[{"id":1,"filename":"a.pdf","warning":"phishing","tags":["x"],"letter_kind":"hologram"},{"id":2,"filename":"b.pdf","suspicious":true}]}"#.utf8))
        #expect(newer.recent.map(\.warning) == [nil, .scam], "an unknown tag hides neither the document nor the next one's warning")
        #expect(!letterKinds.contains("hologram") && letterKinds.count == 19)
    }
}
