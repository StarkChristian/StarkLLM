import Foundation
import Testing
@testable import StarkCore

/// The Android app's DeadlinesTest.kt, and the texts of CalendarInsert.kt
struct DeadlineTests {
    private func d(_ key: String, _ date: String, _ state: String, done: Bool = false, more: String = "") throws -> Deadline {
        try JSONDecoder().decode(Deadline.self, from: Data(#"{"key":"\#(key)","date":"\#(date)","state":"\#(state)","done":\#(done)\#(more)}"#.utf8))
    }

    @Test func overdueFirstThenTodayThenThisWeekThenLaterAndNothingDone() throws {
        let list = [try d("later", "2026-12-15", "upcoming"), try d("done", "2026-11-01", "overdue", done: true),
                    try d("soon2", "2026-11-24", "soon"), try d("today", "2026-11-19", "today"),
                    try d("soon1", "2026-11-22", "soon"), try d("overdue", "2026-11-10", "overdue")]
        #expect(openDeadlines(list).map(\.key) == ["overdue", "today", "soon1", "soon2", "later"])
        let groups = groupedDeadlines(list + [try d("new", "2027-01-01", "someday")])
        #expect(groups.map(\.state) == ["overdue", "today", "soon", "upcoming", "done"])
        #expect(groups[3].deadlines.map(\.key) == ["later", "new"])
        #expect(groups[4].deadlines.map(\.key) == ["done"])
    }

    @Test func theUrgencyIsThePcsState() throws {
        #expect(try d("a", "2000-01-01", "upcoming").urgency == .later)
        #expect(try d("a", "2099-01-01", "overdue").urgency == .overdue)
        #expect(try d("a", "2026-01-01", "today").urgency == .thisWeek)
        #expect(try d("a", "2026-01-01", "overdue", done: true).urgency == .done)
    }

    @Test func theCalendarEvent() throws {
        let full = try d("a", "2026-12-15", "soon", more: #","sender":"Stadtwerke","amount":"52,40 EUR","text":" Zahlen. ","filename":"a.pdf""#)
        #expect(full.eventTitle == "Stadtwerke · 52,40 EUR" && full.eventNotes == "Zahlen.\n\na.pdf" && Bidi.plain(full.what) == full.eventTitle)
        #expect(full.day == DateComponents(year: 2026, month: 12, day: 15))
        let bare = try d("a", "bald", "soon", more: #","text":"Bitte zahlen""#)
        #expect(bare.eventTitle == "Bitte zahlen" && bare.day == nil)
        #expect(full.shownTitle == "\u{2068}Stadtwerke\u{2069} · \u{2068}52,40 EUR\u{2069}", "each piece isolated")
        #expect(isoDay("2026-13-01") == nil && isoDay("2026-02-30") == nil && isoDay("") == nil)
    }
}
