import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Deadline reminders against stand-ins for the PC and the notifications
@MainActor
struct ReminderTests {
    private func deadlines(_ today: String = "2026-11-30") throws -> Deadlines {
        try JSONDecoder().decode(Deadlines.self, from: Data(#"""
        {"today":"\#(today)","deadlines":[
        {"key":"later","date":"2026-12-24","state":"upcoming","days":24,"sender":"D"},
        {"key":"soon","date":"2026-12-03","state":"soon","days":3,"sender":"Tax office","amount":"12 EUR","text":"Send the form."},
        {"key":"done","date":"2026-11-01","state":"overdue","done":true},
        {"key":"over","date":"2026-11-20","state":"overdue","days":-10,"title":"Fine","text":"Pay."}]}
        """#.utf8))
    }

    @Test func offByDefaultNothingIsAskedOrShown() async throws {
        let n = FakeNotifier(), pc = FakeDeadlines(try deadlines())
        let r = reminders(n, pc)
        await r.run()
        await r.check()
        r.plan()
        #expect(!r.isOn && n.shown.isEmpty && n.asked == 0 && pc.reads == 0 && pc.scheduled == 0)
    }

    @Test func switchedOnItShowsWhatIsDueOnceADay() async throws {
        let n = FakeNotifier(), pc = FakeDeadlines(try deadlines())
        let r = reminders(n, pc)
        var widget = 0
        r.onDeadlines = { widget = $0.count }
        await r.set(true)
        #expect(n.shown.map(\.id) == ["over", "soon"].map(Reminders.hash) && pc.scheduled == 1 && widget == 4)
        #expect(Bidi.plain(n.shown[1].title).contains("Tax office · 12\u{00A0}EUR") && n.shown[1].body == "Send the form.")
        await r.run()
        #expect(n.shown.count == 2 && pc.scheduled == 2)
        pc.value = try deadlines("2026-12-01")
        await r.run()
        #expect(n.shown.count == 4)
    }

    @Test func aDoneOrRemovedDeadlineTakesItsReminderAway() async throws {
        let n = FakeNotifier(), pc = FakeDeadlines(try deadlines())
        let r = reminders(n, pc)
        await r.set(true)
        #expect(n.removed.isEmpty)
        var now = pc.value!.deadlines
        now[now.firstIndex { $0.key == "soon" }!].done = true
        r.settle(now)
        #expect(n.removed == ["soon"].map(Reminders.hash))
        r.settle(now.filter { $0.key != "over" })
        #expect(n.removed == ["soon"].map(Reminders.hash) + ["over", "soon"].map(Reminders.hash).sorted())
    }

    @Test func withTheAppLockNoContents() async throws {
        let n = FakeNotifier(), pc = FakeDeadlines(try deadlines())
        let r = reminders(n, pc)
        r.locked = { true }
        await r.set(true)
        #expect(n.shown.count == 2)
        #expect(n.shown.allSatisfy { $0.title == String(localized: "reminder_public_title") && $0.body == String(localized: "reminder_public_text") })
    }

    @Test func theLiveRemindersFollowTheAppLockWithoutAScreen() {
        let live = Reminders.live(store: LinkStore(directory: FileManager.default.temporaryDirectory, vault: MemoryVault()))
        #expect(live.locked() == AppLock.isSwitchedOn && live.onDeadlines != nil)
        UserDefaults.standard.set(true, forKey: "appLock")
        #expect(live.locked())
        UserDefaults.standard.removeObject(forKey: "appLock")
    }

    @Test func withoutPermissionItStaysOff() async throws {
        let n = FakeNotifier(), pc = FakeDeadlines(try deadlines())
        n.allow = false
        let r = reminders(n, pc)
        await r.set(true)
        #expect(!r.isOn && r.denied && pc.scheduled == 0 && pc.reads == 0)
    }

    @Test func permissionTakenAwayLaterShowsNothing() async throws {
        let n = FakeNotifier(), pc = FakeDeadlines(try deadlines())
        let r = reminders(n, pc)
        await r.set(true)
        n.allow = false
        pc.value = try deadlines("2026-12-01")
        await r.run()
        #expect(n.shown.count == 2)
    }

    @Test func aPcThatDoesNotAnswerShowsNothing() async {
        let n = FakeNotifier(), pc = FakeDeadlines(nil)
        let r = reminders(n, pc)
        await r.set(true)
        #expect(r.isOn && n.shown.isEmpty && pc.scheduled == 1)
    }

    @Test func switchedOffEverythingIsCleared() async throws {
        let n = FakeNotifier(), pc = FakeDeadlines(try deadlines())
        let r = reminders(n, pc)
        await r.set(true)
        await r.set(false)
        #expect(!r.isOn && pc.cancelled == 1 && n.cleared == 1)
        await r.set(true)
        #expect(n.shown.count == 4)
    }

    @Test func atMostFive() throws {
        let many = (0..<9).map { #"{"key":"\#($0)","date":"2026-11-1\#($0)","state":"overdue"}"# }.joined(separator: ",")
        let all = try JSONDecoder().decode(Deadlines.self, from: Data(#"{"today":"t","deadlines":[\#(many)]}"#.utf8))
        let now = noonUTC(2026, 11, 20)
        #expect(Reminders.due(all, reminded: [:], now: now).count == 5)
        #expect(Reminders.due(all, reminded: [Reminders.hash("8"): "t", Reminders.hash("7"): "y"], now: now).map(\.key) == ["7", "6", "5", "4"], "the newest overdue ones")
    }

    @Test func oldOverdueOnesDoNotTakeThePlacesAndTheMostPressingIsOnTop() async throws {
        let old = (1...6).map { #"{"key":"old\#($0)","date":"2026-02-0\#($0)","state":"overdue","days":-30\#($0)}"# }
        let list = old + [#"{"key":"yesterday","date":"2026-12-13","state":"overdue","days":-1}"#,
                          #"{"key":"soon","date":"2026-12-16","state":"soon","days":2}"#, #"{"key":"today","date":"2026-12-14","state":"today"}"#]
        let all = try JSONDecoder().decode(Deadlines.self, from: Data(#"{"today":"t","deadlines":[\#(list.joined(separator: ","))]}"#.utf8))
        let now = noonUTC(2026, 12, 14)
        #expect(Reminders.due(all, reminded: [:], now: now).map(\.key) == ["today", "soon", "yesterday"])
        let n = FakeNotifier()
        await reminders(n, FakeDeadlines(all), now: now).set(true)
        #expect(n.shown.map(\.id) == ["yesterday", "soon", "today"].map(Reminders.hash), "the newest notification is on top")
    }

    @Test func aSlowPcIsGivenUp() async {
        let start = ContinuousClock.now
        let result: Int? = await within(seconds: 0.1) {
            try? await Task.sleep(for: .seconds(5))
            return 1
        }
        #expect(result == nil && ContinuousClock.now - start < .seconds(2))
        #expect(await within(seconds: 5) { 7 } == 7)
    }

    @Test func iOSKnowsTheTask() {
        #expect(Bundle.main.object(forInfoDictionaryKey: "BGTaskSchedulerPermittedIdentifiers") as? [String] == [Reminders.taskID])
        #expect(Bundle.main.object(forInfoDictionaryKey: "UIBackgroundModes") as? [String] == ["fetch"])
    }

    private func reminders(_ n: FakeNotifier, _ pc: FakeDeadlines, now: Date = noonUTC(2026, 11, 30)) -> Reminders {
        let r = Reminders(prefs: UserDefaults(suiteName: UUID().uuidString)!, notifier: n, read: { await pc.read() },
                          schedule: { pc.scheduled += 1 }, cancel: { pc.cancelled += 1 })
        r.now = { now }
        return r
    }
}

@MainActor
final class FakeDeadlines {
    var value: Deadlines?
    var reads = 0, scheduled = 0, cancelled = 0
    init(_ value: Deadlines?) { self.value = value }
    func read() -> Deadlines? {
        reads += 1
        return value
    }
}

final class FakeNotifier: Notifier, @unchecked Sendable {
    private let lock = NSLock()
    private var _shown: [Reminder] = []
    var allow = true
    var asked = 0
    var cleared = 0
    var shown: [Reminder] { lock.withLock { _shown } }
    func ask() async -> Bool {
        asked += 1
        return allow
    }
    func allowed() async -> Bool { allow }
    func show(_ reminder: Reminder) async { lock.withLock { _shown.append(reminder) } }
    var removed: [String] = []
    func remove(_ ids: [String]) { removed += ids }
    func clear() { cleared += 1 }
    /// what waits in iOS now, the texts it was planned with, and what was taken from the screen
    private var _planned: [String] = []
    var planned: [String] { lock.withLock { _planned } }
    var texts: [String] = []
    var unshown: [String] = []
    /// runs once while iOS is still taking a plan
    var whilePlanning: (@Sendable () async -> Void)?
    func plan(_ days: [String], title: String, body: String) async {
        if let work = whilePlanning {
            whilePlanning = nil
            await work()
        }
        lock.withLock { _planned = days }
        texts = [title, body]
    }
    func removePlanned(shown days: [String]) { unshown += days }
    func cancelPlanned() { lock.withLock { _planned = [] } }
}
