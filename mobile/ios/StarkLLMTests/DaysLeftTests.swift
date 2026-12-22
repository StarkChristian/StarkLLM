import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// noon UTC of a day: the same date in every time zone from -11 to +11 hours
func noonUTC(_ year: Int, _ month: Int, _ day: Int) -> Date {
    var calendar = Calendar(identifier: .gregorian)
    calendar.timeZone = .gmt
    return calendar.date(from: DateComponents(year: year, month: month, day: day, hour: 12))!
}

/// The days left are counted on the phone from the deadline's date, also when the app stays open over midnight, and a
/// list that could not be read again says it is old (Android: DaysLeftTest.kt)
@MainActor
struct DaysLeftTests {
    private let berlin = TimeZone(identifier: "Europe/Berlin")!
    private let paired = PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d")

    private func at(_ month: Int, _ day: Int, _ hour: Int, _ minute: Int, _ second: Int = 0) -> Date {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = berlin
        return calendar.date(from: DateComponents(year: 2026, month: month, day: day, hour: hour, minute: minute, second: second))!
    }

    private func model(_ service: FakeChat) -> PCModel {
        let pc = PCModel(pc: paired, service: service, prefs: UserDefaults(suiteName: UUID().uuidString)!)
        pc.timeZone = { self.berlin }
        return pc
    }

    @Test func theAppOpenOverMidnightCountsAgain() async {
        let service = FakeChat()
        // the PC's own number is from the day before: it says 3 days and "soon" for 22 December
        service.deadlineList = #"{"deadlines":[{"key":"a","date":"2026-12-22","state":"soon","days":3}]}"#
        let pc = model(service)
        pc.now = { self.at(12, 20, 23, 59, 30) }
        await pc.refresh()
        #expect(pc.deadlines?.first?.days == 2, "from the date, not the stored 3")
        var widget: [Deadline] = []
        pc.onDeadlines = { widget = $0 }
        pc.now = { self.at(12, 21, 0, 0, 1) }
        pc.dayChanged()
        #expect(pc.deadlines?.first?.days == 1 && pc.deadlines?.first?.state == "soon" && widget.first?.days == 1)
        pc.now = { self.at(12, 22, 0, 0, 1) }
        pc.dayChanged()
        #expect(pc.deadlines?.first?.state == "today")
        pc.now = { self.at(12, 23, 0, 0, 1) }
        pc.dayChanged()
        #expect(pc.deadlines?.first?.state == "overdue" && pc.deadlines?.first?.days == -1)
    }

    @Test func theListThatCameBackIsCountedForToday() async {
        let service = FakeChat()
        service.deadlineList = #"{"deadlines":[{"key":"a","date":"2026-12-20","state":"upcoming","days":9}]}"#
        let pc = model(service)
        pc.now = { self.at(12, 20, 8, 0) }
        await pc.loadDeadlines()
        #expect(pc.deadlines?.first?.state == "today" && pc.deadlines?.first?.days == 0)
    }

    @Test func aFailedReadSaysTheListIsOldAndIsNotConnected() async {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        #expect(pc.connectionText == String(localized: "connected") && !pc.deadlinesKept)

        service.deadlinesFail = .unreachable
        await pc.refresh()
        #expect(pc.deadlines?.count == 1, "the old list stays")
        #expect(pc.deadlinesKept, "and says it is old (deadlines_kept_ios)")
        #expect(pc.connectionText == String(localized: "not_connected") && !pc.reachable)

        service.deadlinesFail = nil
        await pc.refresh()
        #expect(!pc.deadlinesKept && pc.connectionText == String(localized: "connected"))

        // the same when only the deadlines page asks
        service.deadlinesFail = .unreachable
        await pc.loadDeadlines()
        #expect(pc.deadlinesKept && pc.connectionText == String(localized: "not_connected"))
    }

    @Test func aSilentPCOrAFailedQuietReadLeavesAListThatSaysItIsOld() async {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        service.deadlinesFail = .noAnswer
        await pc.refresh()
        #expect(pc.deadlinesKept && pc.connectionText == String(localized: "connection_busy"))
        service.deadlinesFail = nil
        await pc.loadDeadlines()
        #expect(!pc.deadlinesKept)
        service.deadlinesFail = .server
        await pc.refreshDeadlines()
        #expect(pc.deadlinesKept)
    }

    @Test func aNewTimeZoneCountsFromTheDateThere() async {
        let service = FakeChat()
        service.deadlineList = #"{"deadlines":[{"key":"a","date":"2026-12-22","state":"soon","days":2}]}"#
        let pc = model(service)
        pc.now = { self.at(12, 20, 23, 0) }
        await pc.refresh()
        #expect(pc.deadlines?.first?.days == 2)
        pc.timeZone = { TimeZone(identifier: "Asia/Tokyo")! }      // there it is the 21st already
        pc.dayChanged()
        #expect(pc.deadlines?.first?.days == 1)
    }

    @Test func theDayChangingKeepsTheOldListMarked() async {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        service.deadlinesFail = .unreachable
        await pc.refresh()
        pc.now = { self.at(12, 21, 0, 0, 1) }
        pc.dayChanged()
        #expect(pc.deadlinesKept)
    }

    @Test func theReminderSaysTheDaysOfToday() throws {
        let all = try JSONDecoder().decode(Deadlines.self, from: Data(#"""
        {"today":"2026-12-19","deadlines":[{"key":"a","date":"2026-12-22","state":"soon","days":3}]}
        """#.utf8))
        let due = Reminders.due(all, reminded: [:], now: noonUTC(2026, 12, 21))
        #expect(due.first?.days == 1)
        let one = String.localizedStringWithFormat(NSLocalizedString("deadline_in_days", comment: ""), 1)
        #expect(Reminders.reminder(due[0], locked: false).title.lowercased().contains(one.lowercased()))
    }
}
