import Foundation
import Testing
@testable import StarkCore

/// The Android app's DeadlinesTest.kt, and the texts of CalendarInsert.kt
struct DeadlineTests {
    private let berlin = TimeZone(identifier: "Europe/Berlin")!

    /// a moment on a day of Berlin
    private func at(_ month: Int, _ day: Int, _ hour: Int = 12, _ minute: Int = 0, _ second: Int = 0, year: Int = 2026) -> Date {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = berlin
        return calendar.date(from: DateComponents(year: year, month: month, day: day, hour: hour, minute: minute, second: second))!
    }

    /// the one deadline of the list, counted for `now`
    private func shown(_ date: String, days: Int = 99, _ state: String = "upcoming", now: Date) -> Deadline {
        openDeadlines([Deadline(key: "k", date: date, days: days, state: state)], now: now, timeZone: berlin)[0]
    }

    private func d(_ key: String, _ date: String, _ state: String, done: Bool = false, more: String = "") throws -> Deadline {
        try JSONDecoder().decode(Deadline.self, from: Data(#"{"key":"\#(key)","date":"\#(date)","state":"\#(state)","done":\#(done)\#(more)}"#.utf8))
    }

    @Test func theGroupsOfTheDeadlinesPage() throws {
        let list = [try d("later", "2026-12-15", "upcoming"), try d("done", "2026-11-01", "overdue", done: true),
                    try d("soon2", "2026-11-24", "soon"), try d("today", "2026-11-19", "today"),
                    try d("soon1", "2026-11-22", "soon"), try d("overdue", "2026-11-10", "overdue")]
        let groups = groupedDeadlines(list + [try d("new", "2027-01-01", "someday")], now: at(11, 19), timeZone: berlin)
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
        let now = at(12, 14)
        #expect(openDeadlines(list, now: now, timeZone: berlin).map(\.key) == ["today", "soon1", "soon2", "yesterday", "last-week", "later", "nov", "feb"])
        #expect(openDeadlines(list, now: now, timeZone: berlin).filter(\.isPressing).map(\.key) == ["today", "soon1", "soon2", "yesterday", "last-week"])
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

    /// The PC's number may be from yesterday: the days come from the date and the phone's day
    @Test func anOldStoredNumberNextToACorrectDate() {
        let d = shown("2026-12-22", days: 3, "soon", now: at(12, 20))
        #expect(d.days == 2 && d.state == "soon")
        let overdue = shown("2026-12-19", days: 0, "today", now: at(12, 20))
        #expect(overdue.days == -1 && overdue.state == "overdue" && overdue.urgency == .overdue)
        let today = shown("2026-12-20", days: 5, "upcoming", now: at(12, 20))
        #expect(today.days == 0 && today.state == "today")
        #expect(shown("2026-12-27", days: 9, now: at(12, 20)).state == "soon" && shown("2026-12-28", days: 1, "soon", now: at(12, 20)).state == "upcoming")
    }

    @Test func justBeforeAndAfterMidnight() {
        #expect(shown("2026-12-21", now: at(12, 20, 23, 59, 59)).days == 1)
        #expect(shown("2026-12-21", now: at(12, 21, 0, 0, 0)).state == "today")
        #expect(shown("2026-12-21", now: at(12, 21, 23, 59, 59)).state == "today")
        #expect(shown("2026-12-21", now: at(12, 22, 0, 0, 1)).state == "overdue")
        // 00:30 in Berlin is still the day before in UTC: the phone's own zone counts
        let late = at(12, 21, 0, 30)
        #expect(shown("2026-12-21", now: late).state == "today")
        #expect(openDeadlines([Deadline(key: "k", date: "2026-12-21")], now: late, timeZone: .gmt)[0].days == 1)
    }

    /// 29 March 2026 has 23 hours in Berlin, 25 October 2026 has 25: days are counted between dates, not as seconds / 86400
    @Test func summerTimeDoesNotMoveADay() {
        #expect(shown("2026-03-30", now: at(3, 29, 0, 30)).days == 1)
        #expect(shown("2026-03-29", now: at(3, 28, 23, 30)).days == 1)
        #expect(shown("2026-03-30", now: at(3, 29, 23, 30)).days == 1)
        #expect(shown("2026-10-26", now: at(10, 25, 0, 30)).days == 1)
        #expect(shown("2026-10-26", now: at(10, 25, 23, 30)).days == 1)
        #expect(shown("2026-10-25", now: at(10, 24, 23, 30)).days == 1)
        #expect(shown("2026-10-26", now: at(10, 25, 12)).state == "soon" && shown("2026-10-25", now: at(10, 25, 12)).state == "today")
    }

    @Test func theOrderFollowsTheDatesNotTheStoredNumbers() {
        let list = [Deadline(key: "later", date: "2026-12-25", days: 1, state: "soon"), Deadline(key: "sooner", date: "2026-12-21", days: 9),
                    Deadline(key: "past", date: "2026-12-19", days: 0, state: "today")]
        #expect(openDeadlines(list, now: at(12, 20), timeZone: berlin).map(\.key) == ["sooner", "later", "past"])
        #expect(groupedDeadlines(list, now: at(12, 20), timeZone: berlin).map(\.state) == ["overdue", "soon"])
    }

    @Test func aMissingDateKeepsThePcsNumber() {
        for date in ["", "bald", "2026-02-30"] {
            let d = shown(date, days: 4, "soon", now: at(12, 20))
            #expect(d.days == 4 && d.state == "soon", "\(date)")
        }
    }

    @Test func theCalendarEvent() throws {
        let full = try d("a", "2026-12-15", "soon", more: #","sender":"Stadtwerke","amount":"52,40 EUR","text":" Zahlen. ","filename":"a.pdf""#)
        #expect(full.eventTitle == Bidi.plain(full.shownTitle) && full.eventNotes == "Zahlen.\n\na.pdf" && Bidi.plain(full.what) == full.eventTitle)
        #expect(full.day == DateComponents(year: 2026, month: 12, day: 15))
        let bare = try d("a", "bald", "soon", more: #","text":"Bitte zahlen""#)
        #expect(bare.eventTitle == "Bitte zahlen" && bare.day == nil)
        #expect(full.shownTitle(locale: Locale(identifier: "de_DE")) == "\u{2068}Stadtwerke\u{2069} · \u{2068}52,40\u{00A0}EUR\u{2069}", "each piece isolated")
        #expect(full.shownTitle(locale: Locale(identifier: "en_GB")) == "\u{2068}Stadtwerke\u{2069} · \u{2068}52.40\u{00A0}EUR\u{2069}", "the amount in the app's language")
        #expect(isoDay("2026-13-01") == nil && isoDay("2026-02-30") == nil && isoDay("") == nil)
    }
}
