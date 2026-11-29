import Foundation
import StarkCore

/// Every date the app shows (the Android app's `ui/Dates.kt`). The data stays ISO and Gregorian; only the text changes:
/// the Persian interface shows the Solar Hijri calendar with Persian digits, every other language (Arabic included) its
/// own medium Gregorian date.
enum Dates {
    static func show(_ iso: String, locale: Locale = .current) -> String {
        guard let day = isoDay(iso), let date = gregorian.date(from: day) else { return iso }
        let f = DateFormatter()
        f.timeZone = gregorian.timeZone
        if solarHijri(locale) {
            f.locale = Locale(identifier: "fa_IR@calendar=persian")
            f.calendar = Calendar(identifier: .persian)
            f.calendar.timeZone = gregorian.timeZone
            f.dateFormat = "d MMMM y"
        } else {
            f.locale = locale
            f.calendar = gregorian
            f.dateStyle = .medium
        }
        return f.string(from: date)
    }

    /// The date of a deadline from a letter: in the Persian interface also the letter's own Gregorian date, kept left to
    /// right (a Unicode isolate), so the user finds it in the letter.
    static func deadline(_ iso: String, locale: Locale = .current) -> String {
        guard solarHijri(locale), let d = isoDay(iso), let y = d.year, let m = d.month, let day = d.day else {
            return show(iso, locale: locale)
        }
        let original = String(format: "%02d.%02d.%04d", locale: Locale(identifier: "en_US_POSIX"), day, m, y)
        return "\(show(iso, locale: locale)) \u{2066}(\(original))\u{2069}"
    }

    static func solarHijri(_ locale: Locale) -> Bool { locale.language.languageCode?.identifier == "fa" }

    private static let gregorian: Calendar = {
        var c = Calendar(identifier: .gregorian)
        c.timeZone = .gmt
        return c
    }()
}

extension Deadline {
    /// "Overdue", "Due today", "in 3 days": the PC's own count, never one made in the app
    var relativeText: String {
        if done { return "" }
        switch state {
        case "overdue": return String(localized: "deadline_overdue")
        case "today": return String(localized: "deadline_today")
        default: return String.localizedStringWithFormat(NSLocalizedString("deadline_in_days", comment: ""), days)
        }
    }
}
