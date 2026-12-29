import EventKit
import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Dates as Android's DatesTest.kt, the calendar event, and "done" only after the PC agreed
@MainActor
struct DeadlinesTests {
    private let fa = Locale(identifier: "fa")

    /// Persian script is built from code points (scripts/check-languages.py)
    private func persian(_ day: Int, _ month: String, _ year: Int) -> String {
        func digits(_ n: Int) -> String { String(String.UnicodeScalarView(String(n).unicodeScalars.map { Unicode.Scalar($0.value - 48 + 0x06F0)! })) }
        return "\(digits(day)) \(month) \(digits(year))"
    }

    private let azar = "\u{0622}\u{0630}\u{0631}", esfand = "\u{0627}\u{0633}\u{0641}\u{0646}\u{062F}"
    private let farvardin = "\u{0641}\u{0631}\u{0648}\u{0631}\u{062F}\u{06CC}\u{0646}"

    @Test func thePersianInterfaceShowsSolarHijri() {
        #expect(Dates.show("2026-11-29", locale: fa, calendar: .auto) == persian(8, azar, 1405))
        #expect(Dates.show("2026-03-20", locale: fa, calendar: .auto) == persian(29, esfand, 1404))
        #expect(Dates.show("2026-03-21", locale: fa, calendar: .auto) == persian(1, farvardin, 1405))
        #expect(Dates.show("2025-03-20", locale: fa, calendar: .auto) == persian(30, esfand, 1403))
        #expect(Dates.deadline("2026-11-29", locale: fa, calendar: .auto) == persian(8, azar, 1405) + " \u{2066}(29.11.2026)\u{2069}")
    }

    @Test func everyOtherLanguageStaysGregorian() {
        #expect(Dates.show("2026-11-29", locale: Locale(identifier: "de_DE"), calendar: .auto) == "29.11.2026")
        for id in ["ar", "ar_SA", "de", "en", "es", "fr", "it", "tr", "zh-Hans", "ja"] {
            let locale = Locale(identifier: id)
            #expect(Dates.deadline("2026-11-29", locale: locale, calendar: .auto) == Dates.show("2026-11-29", locale: locale, calendar: .auto))
        }
        #expect(Dates.show("bald", locale: fa, calendar: .auto) == "bald" && Dates.deadline("2026-13-01") == "2026-13-01")
    }

    @Test(arguments: LocalizationTests.languages)
    func theDaysAreInEveryLanguage(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for n in [1, 2, 5, 11, 100] {
            let format = bundle.localizedString(forKey: "deadline_in_days", value: "\u{0}missing", table: nil)
            let text = String(format: format, locale: Locale(identifier: language), n)
            #expect(!text.contains("missing") && !text.contains("%") && text != "deadline_in_days", "\(language) \(n): \(text)")
        }
    }

    @Test func theEventIsAllDayAndFilledIn() throws {
        let d = try deadline(#"{"key":"a","date":"2026-12-15","sender":"Stadtwerke","amount":"52,40 EUR","text":"Zahlen.","filename":"a.pdf"}"#)
        let event = try #require(CalendarEditor.event(for: d, in: EKEventStore()))
        #expect(event.title == "Stadtwerke · " + Amounts.shown("52,40 EUR") && event.isAllDay && event.notes == "Zahlen.\n\na.pdf")
        #expect(Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: event.startDate)
            == DateComponents(year: 2026, month: 12, day: 15))
        #expect(CalendarEditor.event(for: try deadline(#"{"key":"a","date":"bald"}"#), in: EKEventStore()) == nil)
    }

    @Test func doneNeedsThePcsYes() async throws {
        let service = FakeChat()
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!)
        await pc.loadDeadlines()
        let d = try #require(pc.deadlines?.first)
        service.deleteFails = true
        await pc.setDone(d, true)
        #expect(pc.deadlines?.first?.done == false && pc.notice == String(localized: "error_not_allowed_ios"))
        service.deleteFails = false
        await pc.setDone(d, true)
        #expect(pc.deadlines?.first?.done == true && service.done == ["a true"] && pc.notice == nil)
    }

    private func deadline(_ json: String) throws -> Deadline { try JSONDecoder().decode(Deadline.self, from: Data(json.utf8)) }
}
