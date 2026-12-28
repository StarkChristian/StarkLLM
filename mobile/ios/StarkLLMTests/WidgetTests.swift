import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// What the app hands to the widget
@MainActor
struct WidgetTests {
    let file = WidgetFile(url: FileManager.default.temporaryDirectory.appendingPathComponent("\(UUID().uuidString).json"))

    private func deadlines() throws -> [Deadline] {
        try JSONDecoder().decode([Deadline].self, from: Data(#"""
        [{"key":"d","date":"2026-12-24","state":"upcoming","sender":"D"},{"key":"b","date":"2026-12-01","state":"today","sender":"B","amount":"12 EUR"},
         {"key":"x","date":"2026-11-01","state":"overdue","done":true},{"key":"a","date":"2026-11-20","state":"overdue","title":"A"},
         {"key":"c","date":"2026-12-03","state":"soon","filename":"c.pdf","text":"secret text"}]
        """#.utf8))
    }

    @Test func theNextThreeOpenDeadlines() throws {
        let data = WidgetData(try deadlines(), locked: false, now: noonUTC(2026, 12, 1), timeZone: .gmt)
        #expect(data.count == 4)
        #expect(data.items?.map { Bidi.plain($0.what) } == ["B · 12\u{00A0}EUR", "c.pdf", "A"])
        #expect(data.items?.map(\.urgent) == [true, false, true])
    }

    @Test func theLinesAreCountedAgainForEachDay() throws {
        let data = WidgetData(try deadlines(), locked: false, now: noonUTC(2026, 12, 1), timeZone: .gmt)
        // "c" (3 December) was not urgent when the file was written
        #expect(data.items(on: noonUTC(2026, 12, 1), timeZone: .gmt)?.map(\.urgent) == [true, false, true])
        let later = try #require(data.items(on: noonUTC(2026, 12, 3), timeZone: .gmt))
        #expect(later.map(\.key) == ["c", "b", "a"] && later.map(\.urgent) == [true, true, true], "c is due today and first")
        #expect(WidgetData(count: 1, items: nil).items(on: .now) == nil, "the app lock: no lines")
        let odd = WidgetData(count: 1, items: [.init(key: "k", date: "bald", what: "W", urgent: true)])
        #expect(odd.items(on: noonUTC(2026, 12, 3))?.first?.urgent == true, "a date that cannot be read keeps what the file says")
    }

    @Test func theTimelineHasAnEntryJustAfterEachMidnight() throws {
        var berlin = Calendar(identifier: .gregorian)
        berlin.timeZone = try #require(TimeZone(identifier: "Europe/Berlin"))
        func at(_ m: Int, _ d: Int, _ h: Int, _ min: Int) -> Date { berlin.date(from: DateComponents(year: 2026, month: m, day: d, hour: h, minute: min))! }
        let now = at(12, 20, 22, 30)
        let dates = WidgetData.entryDates(from: now, calendar: berlin)
        #expect(dates.count == 8 && dates[0] == now)
        #expect(dates[1] == at(12, 21, 0, 0).addingTimeInterval(1), "just after the coming midnight")
        // over the summer-time change of 29 March (a day of 23 hours) every entry is one second after a midnight
        let spring = WidgetData.entryDates(from: at(3, 27, 12, 0), calendar: berlin)
        #expect(spring.dropFirst().allSatisfy { berlin.startOfDay(for: $0).addingTimeInterval(1) == $0 })
        #expect(berlin.dateComponents([.day], from: spring[2], to: spring[3]).day == 1 && spring[3].timeIntervalSince(spring[2]) == 23 * 3600)
    }

    @Test func withTheAppLockOnlyTheCountIsInTheFile() throws {
        var reloads = 0
        let feed = WidgetFeed(file: file) { reloads += 1 }
        feed.update(try deadlines(), locked: false)
        #expect(file.read()?.items?.count == 3 && reloads == 1)
        feed.update(try deadlines(), locked: false)
        #expect(reloads == 1, "nothing changed")
        feed.lock()
        #expect(file.read()?.count == 4 && file.read()?.items == nil && reloads == 2)
        let raw = try String(contentsOf: try #require(file.url), encoding: .utf8)
        #expect(!raw.contains("EUR") && !raw.contains("2026") && !raw.contains("pdf"))
        feed.update(try deadlines(), locked: true)
        #expect(reloads == 2)
        feed.update(try deadlines(), locked: false)
        #expect(file.read()?.items?.count == 3)
    }

    @Test func nothingMoreThanItShowsAndNotInBackups() throws {
        let feed = WidgetFeed(file: file) {}
        feed.update(try deadlines(), locked: false, now: noonUTC(2026, 12, 1))       // the 24th is the fourth
        let url = try #require(file.url)
        let raw = try String(contentsOf: url, encoding: .utf8)
        #expect(!raw.contains("secret text") && !raw.contains("2026-12-24"))
        #expect(try url.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
    }

    @Test func unpairingClearsIt() throws {
        let feed = WidgetFeed(file: file) {}
        feed.update(try deadlines(), locked: false)
        feed.clear()
        #expect(file.read() == nil && !FileManager.default.fileExists(atPath: file.url!.path))
        feed.lock()
        #expect(file.read() == nil)
    }

    @Test func withoutAnAppGroupNothingHappens() throws {
        WidgetFeed(file: WidgetFile(url: nil)) { Issue.record("no reload expected") }.update(try deadlines(), locked: false)
    }

    @Test func theModelReportsItsDeadlines() async throws {
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: FakeChat(),
                         prefs: UserDefaults(suiteName: UUID().uuidString)!)
        var seen: [[Bool]] = []
        pc.onDeadlines = { seen.append($0.map(\.done)) }
        await pc.loadDeadlines()
        await pc.setDone(try #require(pc.deadlines?.first), true)
        #expect(seen == [[false], [true]])
    }

    @Test func theAppAndTheWidgetShareTheGroup() {
        #expect(WidgetFile.shared.url != nil, "the App Group is in the app's entitlements")
    }

    @Test func switchingTheLockIsReported() async {
        let lock = AppLock(prefs: UserDefaults(suiteName: UUID().uuidString)!, check: FakeCheck())
        var seen: [Bool] = []
        lock.onSwitch = { seen.append($0) }
        await lock.set(true)
        await lock.set(false)
        #expect(seen == [true, false])
    }
}
