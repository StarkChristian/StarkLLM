import Foundation
import StarkCore
import StarkLink
import Testing
@testable import StarkLLM

/// The demo's sample data fit together: the electricity bill has one due date, amounts are written as the language does.
struct DemoTests {
    @Test func theBillHasOneDueDate() throws {
        let demo = DemoChatService()
        let bill = try #require(try demo.sampleDeadlines().deadlines.first { $0.filename == "electricity.pdf" })
        #expect(bill.date == DemoChatService.day(bill.days))
        #expect(Bidi.plain(demo.answer).contains(Bidi.plain(Dates.deadline(bill.date))), "\(demo.answer)")
    }

    @Test func amountsAreWrittenAsTheLanguageDoes() {
        #expect(DemoChatService.euros(35, locale: Locale(identifier: "de")) == "35,00\u{A0}\u{20AC}")
        #expect(DemoChatService.euros(52.40, locale: Locale(identifier: "en")) == "\u{20AC}52.40")
    }

    /// real pairings on this device are not listed in the demo, and are there again after it
    @Test func theDemoListsOnlyItsOwnPC() {
        let real = ["a", "b"].map { PairedPC(pcName: "PC \($0)", addresses: ["192.0.2.1"], port: 1, fingerprint: $0, deviceID: $0) }
        let demo = DemoChatService.pc
        #expect(DemoChatService.listed(demo, stored: real, demo: true).map(\.id) == [demo.id])
        #expect(DemoChatService.listed(demo, stored: [], demo: true).map(\.id) == [demo.id])
        #expect(DemoChatService.listed(real[0], stored: real, demo: false).map(\.id) == real.map(\.id))
    }
}
