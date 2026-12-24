import Foundation

/// How urgent a deadline is. The days and the state are counted on the phone from the deadline's own date and the phone's
/// date (`onDay`, with the PC's rules from deadlines_service.py: overdue, today, soon = within a week, upcoming): the number
/// the PC stored may be from yesterday. Only a date that cannot be read keeps the PC's number and state. (Android: `Letters.kt`)
public enum Urgency: Sendable { case overdue, thisWeek, later, done }

extension Deadline: Identifiable {
    public var id: String { key }

    public var urgency: Urgency {
        if done { return .done }
        switch state {
        case "overdue": return .overdue
        case "today", "soon": return .thisWeek
        default: return .later
        }
    }

    /// "Stadtwerke Aachen GmbH · 52,40 EUR": what the deadline is about, the amount in the app's language (each piece isolated: Bidi)
    public var what: String { Bidi.joined([sender ?? title, shownAmount()].compactMap { $0 }) }

    /// the amount as the app's language writes it
    func shownAmount(locale: Locale = .current) -> String? { amount.map { Amounts.shown($0, locale: locale) } }

    /// the title of the calendar event (plain text: it is kept in the calendar)
    public var eventTitle: String { Bidi.plain(shownTitle) }

    /// the title of the calendar event, to show in the app (each piece isolated: Bidi)
    public var shownTitle: String { shownTitle(locale: .current) }

    func shownTitle(locale: Locale) -> String {
        let parts = [sender ?? title ?? filename, shownAmount(locale: locale)].compactMap { $0 }
        return parts.joined().trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            ? Bidi.isolated(String(text.prefix(80))) : Bidi.joined(parts)
    }

    /// the sentence the date was read from, and the letter it is in
    public var eventNotes: String {
        let sentence = text.trimmingCharacters(in: .whitespacesAndNewlines)
        return [sentence.isEmpty ? nil : sentence, filename].compactMap { $0 }.joined(separator: "\n\n")
    }

    /// year, month and day of a readable date, else nil
    public var day: DateComponents? { isoDay(date) }

    /// The deadline counted for `today` with the PC's rules (`_state`): whole calendar days between two dates of the Gregorian
    /// calendar, so summer time cannot move a day. A date that cannot be read keeps the PC's days and state.
    public func onDay(_ today: DateComponents) -> Deadline {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = .gmt
        guard let day, let due = calendar.date(from: day),
              let now = calendar.date(from: DateComponents(year: today.year, month: today.month, day: today.day)),
              let left = calendar.dateComponents([.day], from: now, to: due).day else { return self }
        var d = self
        d.days = left
        d.state = left < 0 ? "overdue" : left == 0 ? "today" : left <= 7 ? "soon" : "upcoming"
        return d
    }
}

/// the day by this device's clock, in its own time zone
public func dayHere(_ now: Date = Date(), timeZone: TimeZone = .current) -> DateComponents {
    var calendar = Calendar(identifier: .gregorian)
    calendar.timeZone = timeZone
    return calendar.dateComponents([.year, .month, .day], from: now)
}

/// "2026-11-29" as year, month and day; nil for anything that is not a day of the calendar
public func isoDay(_ iso: String) -> DateComponents? {
    guard let m = iso.trimmingCharacters(in: .whitespaces).wholeMatch(of: #/([0-9]{4})-([0-9]{2})-([0-9]{2})/#) else { return nil }
    let c = DateComponents(year: Int(m.1), month: Int(m.2), day: Int(m.3))
    return c.isValidDate(in: Calendar(identifier: .gregorian)) ? c : nil
}

private let states = ["overdue", "today", "soon", "upcoming"]

/// overdue for at most this many days: still pressing (reminders, first lines of Today and the widget)
public let recentOverdueDays = 14

extension Deadline {
    /// due today or within a week, or overdue for at most two weeks: what reminders are about
    public var isPressing: Bool { pressing < 3 }

    fileprivate var pressing: Int {
        switch state {
        case "today": 0
        case "soon": 1
        case "overdue": abs(days) <= recentOverdueDays ? 2 : 4
        case "upcoming": 3
        default: 5
        }
    }
}

/// What is still open, most pressing first: due today, then this week (nearest first), then overdue for at most two
/// weeks (newest first), then later ones, then older overdue ones (newest first). Today and the widget show the first
/// lines, the reminders follow the same order. (Android: `PRESSING_FIRST`, #573)
public func openDeadlines(_ all: [Deadline], now: Date = Date(), timeZone: TimeZone = .current) -> [Deadline] {
    let today = dayHere(now, timeZone: timeZone)
    return all.filter { !$0.done }.map { $0.onDay(today) }.sorted { a, b in
        if a.pressing != b.pressing { return a.pressing < b.pressing }
        if a.state == "overdue" { return (abs(a.days), b.date) < (abs(b.days), a.date) }
        return (a.date, a.days) < (b.date, b.days)
    }
}

/// the groups of the deadlines screen, in this order; an unknown state of a newer PC counts as "upcoming"
public func groupedDeadlines(_ all: [Deadline], now: Date = Date(), timeZone: TimeZone = .current) -> [(state: String, deadlines: [Deadline])] {
    let open = openDeadlines(all, now: now, timeZone: timeZone)
    let groups = states.map { s in
        (state: s, deadlines: open.filter { $0.state == s || (s == "upcoming" && !states.contains($0.state)) })
    }
    return (groups + [(state: "done", deadlines: all.filter(\.done))]).filter { !$0.deadlines.isEmpty }
}
