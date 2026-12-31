import Foundation
import StarkCore

/// The calendar of the dates the app writes, as on the PC (frontend/src/i18n/locales.js): the same four values
enum CalendarChoice: String, CaseIterable, Identifiable, Sendable {
    /// by language: Persian is Solar Hijri, every other language (Arabic included) Gregorian
    case auto, gregory, persian
    case islamic = "islamic-umalqura"

    static let key = "calendar"
    /// for the PC's answers (only "gregory" makes a difference there)
    static let header = "X-StarkLLM-Calendar"

    var id: String { rawValue }

    /// the user's choice; the widget has none of its own and gets it with its data
    static var current: CalendarChoice { of(UserDefaults.standard.string(forKey: key)) }

    static func of(_ value: String?) -> CalendarChoice { value.flatMap(CalendarChoice.init) ?? .auto }

    func identifier(for locale: Locale) -> Calendar.Identifier {
        switch self {
        case .auto: locale.language.languageCode?.identifier == "fa" ? .persian : .gregorian
        case .gregory: .gregorian
        case .persian: .persian
        case .islamic: .islamicUmmAlQura
        }
    }
}

/// Every date the app shows (the Android app's `ui/Dates.kt`). The data stays ISO and Gregorian; only the text changes.
/// The digits and the month names are the language's, the calendar is the user's choice.
enum Dates {
    static func show(_ iso: String, locale: Locale = .current, calendar choice: CalendarChoice = .current) -> String {
        guard let day = isoDay(iso), let date = gregorian.date(from: day) else { return iso }
        return show(date, locale: locale, calendar: choice, zone: .gmt)
    }

    static func show(_ date: Date, locale: Locale = .current, calendar choice: CalendarChoice = .current, zone: TimeZone = .current) -> String {
        let id = choice.identifier(for: locale)
        var calendar = Calendar(identifier: id)
        calendar.timeZone = zone
        let f = DateFormatter()
        f.locale = locale
        f.calendar = calendar
        f.timeZone = zone
        // the digits are the ones of every other number of the app (a Persian iPhone may be set to 0-9)
        if id == .gregorian {
            f.dateStyle = .medium
        } else if locale.language.languageCode?.identifier == "fa" {
            if id == .persian { f.locale = Locale(identifier: "fa_IR@calendar=persian;numbers=\(locale.numberingSystem.identifier)") }
            f.dateFormat = "d MMMM y"
        } else {
            f.dateStyle = .long
        }
        return f.string(from: date)
    }

    /// The date of a deadline from a letter: in a calendar that is not Gregorian also the letter's own Gregorian date,
    /// kept left to right (a Unicode isolate), so the user finds it in the letter.
    static func deadline(_ iso: String, locale: Locale = .current, calendar choice: CalendarChoice = .current) -> String {
        guard choice.identifier(for: locale) != .gregorian, let d = isoDay(iso), let y = d.year, let m = d.month, let day = d.day else {
            return show(iso, locale: locale, calendar: choice)
        }
        let original = String(format: "%02d.%02d.%04d", locale: Locale(identifier: "en_US_POSIX"), day, m, y)
        return "\(show(iso, locale: locale, calendar: choice)) \u{2066}(\(original))\u{2069}"
    }

    /// For VoiceOver: the month as a word ("29. November 2026"), because "29.11.2026" is read as bare numbers. In a
    /// calendar that is not Gregorian the letter's own date follows, with its month as a word too.
    static func spoken(_ iso: String, locale: Locale = .current, calendar choice: CalendarChoice = .current) -> String {
        guard let day = isoDay(iso), let date = gregorian.date(from: day) else { return iso }
        return spoken(date, locale: locale, calendar: choice, zone: .gmt, own: true)
    }

    /// `own`: a date from a letter, which is Gregorian there
    static func spoken(_ date: Date, locale: Locale = .current, calendar choice: CalendarChoice = .current, zone: TimeZone = .current, own: Bool = false) -> String {
        let f = DateFormatter()
        f.locale = locale
        f.calendar = Calendar(identifier: .gregorian)
        f.timeZone = zone
        f.dateStyle = .long
        guard choice.identifier(for: locale) != .gregorian else { return f.string(from: date) }
        // this one has its month as a word already
        let shown = show(date, locale: locale, calendar: choice, zone: zone)
        return own ? "\(shown), \(f.string(from: date))" : shown
    }

    /// the date, and the letter's own date if it is there
    static func lines(_ date: String) -> [String] {
        guard let own = date.range(of: " \u{2066}") else { return [date] }
        return [String(date[..<own.lowerBound]), String(date[date.index(after: own.lowerBound)...])]
    }

    /// "3 December 2026" may take two lines, "03.12.2026" may not
    static func breaks(_ date: String) -> Bool { date.contains(" ") }

    private static let gregorian: Calendar = {
        var c = Calendar(identifier: .gregorian)
        c.timeZone = .gmt
        return c
    }()
}

extension Deadline {
    /// "Overdue", "Due today", "in 3 days": of a deadline counted on this phone from its date (`onDay`, `openDeadlines`)
    var relativeText: String {
        if done { return "" }
        switch state {
        case "overdue": return String(localized: "deadline_overdue")
        case "today": return String(localized: "deadline_today")
        default: return String.localizedStringWithFormat(NSLocalizedString("deadline_in_days", comment: ""), days)
        }
    }
}
