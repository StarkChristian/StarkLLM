import Foundation
import StarkCore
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
}
