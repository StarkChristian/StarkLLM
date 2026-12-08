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
        let data = WidgetData(try deadlines(), locked: false)
        #expect(data.count == 4)
        #expect(data.items?.map { Bidi.plain($0.what) } == ["A", "B · 12 EUR", "c.pdf"])
        #expect(data.items?.map(\.urgent) == [true, true, false])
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
        feed.update(try deadlines(), locked: false)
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
