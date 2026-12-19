import Foundation

/// How urgent a deadline is, from the state the PC gave it (deadlines_service.py: overdue, today, soon = within a week,
/// upcoming). The app does not count days itself while the PC answers: its clock or time zone could differ from the PC's.
/// Only deadlines kept from an earlier day are counted here (`onDay`). (Android: `Letters.kt`)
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

    /// "Stadtwerke Aachen GmbH · 52,40 EUR": what the deadline is about, as the PC read it (each piece isolated: Bidi)
    public var what: String { Bidi.joined([sender ?? title, amount].compactMap { $0 }) }

    /// the title of the calendar event (plain text: it is kept in the calendar)
    public var eventTitle: String { Bidi.plain(shownTitle) }

    /// the title of the calendar event, to show in the app (each piece isolated: Bidi)
    public var shownTitle: String {
        let parts = [sender ?? title ?? filename, amount].compactMap { $0 }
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

    /// A deadline kept from an earlier day, counted again for `today` with the PC's rules (`_state`): what was "today"
    /// yesterday is overdue. A date that cannot be read keeps the PC's state.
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

/// what is still open: overdue first, then today, this week, later; each by date
public func openDeadlines(_ all: [Deadline]) -> [Deadline] {
    func rank(_ d: Deadline) -> Int { states.firstIndex(of: d.state) ?? states.count }
    return all.filter { !$0.done }.sorted { (rank($0), $0.date) < (rank($1), $1.date) }
}

/// the groups of the deadlines screen, in this order; an unknown state of a newer PC counts as "upcoming"
public func groupedDeadlines(_ all: [Deadline]) -> [(state: String, deadlines: [Deadline])] {
    let open = openDeadlines(all)
    let groups = states.map { s in
        (state: s, deadlines: open.filter { $0.state == s || (s == "upcoming" && !states.contains($0.state)) })
    }
    return (groups + [(state: "done", deadlines: all.filter(\.done))]).filter { !$0.deadlines.isEmpty }
}
