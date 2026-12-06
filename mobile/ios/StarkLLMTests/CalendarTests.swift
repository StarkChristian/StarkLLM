import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// The user's calendar, as on the PC
struct CalendarTests {
    private let fa = Locale(identifier: "fa_IR"), de = Locale(identifier: "de_DE")

    @Test func theValuesOfThePc() {
        #expect(CalendarChoice.allCases.map(\.rawValue) == ["auto", "gregory", "persian", "islamic-umalqura"])
        #expect(CalendarChoice.of(nil) == .auto && CalendarChoice.of("maya") == .auto && CalendarChoice.of("islamic-umalqura") == .islamic)
    }

    @Test func automaticIsByLanguage() {
        #expect(CalendarChoice.auto.identifier(for: fa) == .persian)
        for id in ["de", "en", "ar", "ar_SA", "ja", "zh-Hans", "tr"] {
            #expect(CalendarChoice.auto.identifier(for: Locale(identifier: id)) == .gregorian)
        }
    }

    @Test func aPersianReaderInEuropeCanHaveGregorianDates() {
        let text = Dates.deadline("2026-11-29", locale: fa, calendar: .gregory)
        #expect(text == Dates.show("2026-11-29", locale: fa, calendar: .gregory) && !text.contains("("), "no second date")
        // the language's digits: 2026 in Persian digits, not 1405
        #expect(text.contains("\u{06F2}\u{06F0}\u{06F2}\u{06F6}") && !text.contains("\u{06F1}\u{06F4}\u{06F0}\u{06F5}"))
    }

    /// a Persian iPhone in Germany counts with 0-9: its dates too, or both kinds of digits are mixed
    @Test func theDigitsOfADateAreThoseOfTheOtherNumbers() {
        for (id, latin) in [("fa_DE@numbers=latn", true), ("fa_IR", false), ("fa_DE", false), ("fa_IR@numbers=latn", true)] {
            let locale = Locale(identifier: id)
            for calendar in [CalendarChoice.auto, .islamic, .gregory] {
                let text = Dates.show("2026-12-03", locale: locale, calendar: calendar)
                #expect(text.unicodeScalars.contains { ("0"..."9").contains($0) } == latin, "\(id) \(calendar) \(text)")
            }
            #expect(L.number("12", locale: locale) == (latin ? "12" : "\u{6F1}\u{6F2}"))
        }
    }

    @Test func aDateIsNotBrokenInTwo() {
        #expect(Dates.lines("12 Azar 1405 \u{2066}(03.12.2026)\u{2069}") == ["12 Azar 1405", "\u{2066}(03.12.2026)\u{2069}"])
        #expect(Dates.lines("03.12.2026") == ["03.12.2026"] && !Dates.breaks("03.12.2026") && Dates.breaks("3 dic 2026"))
    }

    @Test func otherLanguagesCanHaveTheOtherCalendars() {
        let solar = Dates.deadline("2026-11-29", locale: de, calendar: .persian)
        #expect(solar.contains("1405") && solar.hasSuffix(" \u{2066}(29.11.2026)\u{2069}"))
        let islamic = Dates.deadline("2026-11-29", locale: de, calendar: .islamic)
        #expect(islamic.contains("1448") && islamic.contains("(29.11.2026)"))
        #expect(Dates.deadline("2026-11-29", locale: de, calendar: .gregory) == "29.11.2026")
        #expect(Dates.deadline("2026-11-29", locale: fa, calendar: .islamic).contains("\u{06F1}\u{06F4}\u{06F4}\u{06F8}"))
        #expect(Dates.show("bald", locale: de, calendar: .persian) == "bald")
    }

    @Test func theDayDoesNotMoveWithTheTimeZone() {
        #expect(Dates.show("2026-03-21", locale: de, calendar: .persian).contains("1405"))
        #expect(Dates.show("2026-03-20", locale: de, calendar: .persian).contains("1404"))
    }

    @MainActor @Test func theWidgetGetsTheChoice() throws {
        let all = try JSONDecoder().decode([Deadline].self, from: Data(#"[{"key":"a","date":"2026-11-29","state":"soon"}]"#.utf8))
        #expect(WidgetData(all, locked: false, calendar: .gregory).calendar == "gregory")
        let older = try JSONDecoder().decode(WidgetData.self, from: Data(#"{"count":1}"#.utf8))
        #expect(CalendarChoice.of(older.calendar) == .auto)
    }
}
