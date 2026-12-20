import Foundation
import Testing
@testable import StarkCore

/// The Android app's DeadlinesTest.kt, and the texts of CalendarInsert.kt
struct DeadlineTests {
    private func d(_ key: String, _ date: String, _ state: String, done: Bool = false, more: String = "") throws -> Deadline {
        try JSONDecoder().decode(Deadline.self, from: Data(#"{"key":"\#(key)","date":"\#(date)","state":"\#(state)","done":\#(done)\#(more)}"#.utf8))
    }

    @Test func theGroupsOfTheDeadlinesPage() throws {
        let list = [try d("later", "2026-12-15", "upcoming"), try d("done", "2026-11-01", "overdue", done: true),
                    try d("soon2", "2026-11-24", "soon"), try d("today", "2026-11-19", "today"),
                    try d("soon1", "2026-11-22", "soon"), try d("overdue", "2026-11-10", "overdue")]
        let groups = groupedDeadlines(list + [try d("new", "2027-01-01", "someday")])
        #expect(groups.map(\.state) == ["overdue", "today", "soon", "upcoming", "done"])
        #expect(groups[3].deadlines.map(\.key) == ["later", "new"])
        #expect(groups[4].deadlines.map(\.key) == ["done"])
    }

    /// Today and the widget show the first three; they began with overdue lines from February while the invoice due today
    /// was not among them (#573)
    @Test func mostPressingFirst() throws {
        func o(_ key: String, _ date: String, _ state: String, _ days: Int, done: Bool = false) throws -> Deadline {
            try d(key, date, state, done: done, more: #","days":\#(days)"#)
        }
        let list = [try o("later", "2027-01-15", "upcoming", 32), try o("done", "2026-12-01", "overdue", -13, done: true),
                    try o("feb", "2026-02-10", "overdue", -307), try o("soon2", "2026-12-19", "soon", 5),
                    try o("nov", "2026-11-20", "overdue", -24), try o("today", "2026-12-14", "today", 0),
                    try o("soon1", "2026-12-16", "soon", 2), try o("last-week", "2026-12-08", "overdue", -6),
                    try o("yesterday", "2026-12-13", "overdue", -1)]
        #expect(openDeadlines(list).map(\.key) == ["today", "soon1", "soon2", "yesterday", "last-week", "later", "nov", "feb"])
        #expect(openDeadlines(list).filter(\.isPressing).map(\.key) == ["today", "soon1", "soon2", "yesterday", "last-week"])
        #expect(try o("a", "2026-11-30", "overdue", -14).isPressing && !o("a", "2026-11-29", "overdue", -15).isPressing)
    }

    @Test func theUrgencyIsThePcsState() throws {
        #expect(try d("a", "2000-01-01", "upcoming").urgency == .later)
        #expect(try d("a", "2099-01-01", "overdue").urgency == .overdue)
        #expect(try d("a", "2026-01-01", "today").urgency == .thisWeek)
        #expect(try d("a", "2026-01-01", "overdue", done: true).urgency == .done)
    }

    /// kept from an earlier day: the same rules as the PC's `_state`
    @Test func aKeptDeadlineIsCountedAgain() throws {
        let today = DateComponents(year: 2026, month: 12, day: 16)
        func on(_ date: String, _ state: String = "today") throws -> Deadline { try d("a", date, state).onDay(today) }
        #expect(try on("2026-12-15").state == "overdue" && on("2026-12-15").days == -1)
        #expect(try on("2026-12-16", "soon").state == "today")
        #expect(try on("2026-12-23", "upcoming").state == "soon" && on("2026-12-24", "soon").state == "upcoming")
        #expect(try on("2027-01-01", "upcoming").days == 16, "over the end of the year")
        #expect(try on("bald", "soon").state == "soon", "a date that cannot be read keeps the PC's state")
        let late = Date(timeIntervalSince1970: 1_781_566_200)
        let utc = try #require(TimeZone(identifier: "UTC")), berlin = try #require(TimeZone(identifier: "Europe/Berlin"))
        #expect(dayHere(late, timeZone: utc).day != dayHere(late, timeZone: berlin).day, "23:30 UTC is the next day in Berlin")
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
