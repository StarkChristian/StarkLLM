import Foundation
import StarkCore
import Testing
import UserNotifications
@testable import StarkLLM

/// The reminders planned ahead, against a stand-in for the notifications: they come without the app and the PC
@MainActor
struct AheadTests {
    private let n = FakeNotifier()
    private let prefs = UserDefaults(suiteName: UUID().uuidString)!

    @Test func offByDefaultNothingIsReadOrPlanned() async {
        let r = reminders()
        await r.planAhead { Issue.record("the PC was asked"); return DeadlinesAhead(remindOn: ["2026-12-05"]) }
        #expect(n.planned.isEmpty && n.asked == 0 && !r.plansAhead)
    }

    @Test func eachReadTakesThePlaceOfThePlanAndADeadlineThatIsGoneIsCancelled() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05", "2026-12-02", "2026-12-05"], hintsFrom: ["2026-12-09"]) }
        #expect(n.planned == ["2026-12-02", "2026-12-05"] && r.plansAhead, "one a day, in order")
        #expect(prefs.stringArray(forKey: "hintsAhead") == ["2026-12-09"], "kept, not planned")
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        #expect(n.planned == ["2026-12-05"])
        await r.planAhead { DeadlinesAhead(remindOn: []) }
        #expect(n.planned.isEmpty && r.plansAhead)
    }

    @Test func noContentsWhateverTheAppLock() async {
        let r = await on()
        r.locked = { false }
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        #expect(n.texts == [String(localized: "reminder_public_title"), String(localized: "reminder_public_text")])
    }

    @Test func withoutThePCThePlanStays() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        await r.planAhead { throw APIError(.unreachable) }
        #expect(n.planned == ["2026-12-05"])
        // the app was closed and r again: the plan is known, and still replaced by the next answer
        let again = reminders()
        #expect(again.isOn && again.plansAhead)
        await again.planAhead { DeadlinesAhead(remindOn: ["2026-12-06"]) }
        #expect(n.planned == ["2026-12-06"])
    }

    @Test func anOlderPCPlansNothing() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        await r.planAhead { nil }
        #expect(n.planned.isEmpty && !r.plansAhead)
    }

    @Test func passedDaysAndNonsenseAreLeftOut() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-11-29", "2026-11-30", "2026-02-31", "soon", "2026-12-01"], hintsFrom: ["x"]) }
        #expect(n.planned == ["2026-12-01"], "it is noon: today's nine o'clock has passed")
        #expect(prefs.stringArray(forKey: "hintsAhead") == [])
        r.now = { Self.at(8) }
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-11-30"]) }
        #expect(n.planned == ["2026-11-30"], "at eight it is still to come")
    }

    @Test func iOSKeepsOnlySoMany() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead(remindOn: (1...31).map { String(format: "2027-01-%02d", $0) } + (1...28).map { String(format: "2027-02-%02d", $0) }) }
        #expect(n.planned.count == Reminders.mostDays && n.planned.last == "2027-01-31", "the nearest ones")
    }

    @Test func aDeadlineThatWasShownTodayIsNotRemindedOfTwice() async throws {
        let r = reminders(try deadlines())
        r.now = { Self.at(8) }
        await r.set(true)
        #expect(n.shown.count == 1 && !n.shown[0].quiet)
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-11-30", "2026-12-02"]) }
        #expect(n.planned == ["2026-12-02"])
    }

    @Test func aPlanForTodayGoesWhenTheCheckShowsTheDeadlineFirst() async throws {
        prefs.set(true, forKey: "reminders")
        let r = reminders(try deadlines(), ahead: { throw APIError(.unreachable) })
        r.now = { Self.at(8) }
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-11-30", "2026-12-02"]) }
        #expect(n.planned == ["2026-11-30", "2026-12-02"])
        await r.check()
        #expect(n.shown.count == 1 && n.planned == ["2026-12-02"])
    }

    @Test func afterTodaysPlannedReminderTheContentsComeQuietlyInItsPlace() async throws {
        prefs.set(true, forKey: "reminders")
        let r = reminders(try deadlines(), ahead: { DeadlinesAhead(remindOn: ["2026-11-30", "2026-12-02"]) })
        r.now = { Self.at(8) }
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-11-30", "2026-12-02"]) }
        r.now = { Self.at(12) }
        // read again after nine: today's is still known as shown
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-11-30", "2026-12-02"]) }
        #expect(n.planned == ["2026-12-02"] && n.unshown.isEmpty)
        await r.check()
        #expect(n.shown.count == 1 && n.shown[0].quiet && n.unshown.contains("2026-11-30") && n.planned == ["2026-12-02"])
    }

    @Test func aShownReminderWhoseDeadlineIsGoneIsTakenAway() async {
        let r = await on()
        r.now = { Self.at(8) }
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-11-30"]) }
        r.now = { Self.at(12) }
        await r.planAhead { DeadlinesAhead(remindOn: []) }
        #expect(n.unshown == ["2026-11-30"])
    }

    @Test func switchedOffOrUnpairedNothingStays() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"], hintsFrom: ["2026-12-09"]) }
        await r.set(false)
        #expect(n.planned.isEmpty && !r.plansAhead && prefs.object(forKey: "hintsAhead") == nil)
        await r.set(true)
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        r.forget()
        #expect(n.planned.isEmpty && !r.plansAhead)
    }

    @Test func theAppLockLeavesThePlan() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        r.hideShown()
        #expect(n.planned == ["2026-12-05"] && n.cleared == 1)
    }

    @Test func anAnswerOfThePCBeforeComesTooLate() async {
        let r = await on()
        await r.planAhead {
            await MainActor.run { r.forget() }      // another PC is chosen while this one is asked
            return DeadlinesAhead(remindOn: ["2026-12-05"])
        }
        #expect(n.planned.isEmpty && !r.plansAhead)
    }

    @Test func aNewerPlanIsNotOverwrittenByTheOneBefore() async {
        let r = await on()
        n.whilePlanning = { await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-07"]) } }
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        #expect(n.planned == ["2026-12-07"])
    }

    @Test func switchedOffWhileIOSTakesThePlan() async {
        let r = await on()
        n.whilePlanning = { await r.set(false) }
        await r.planAhead { DeadlinesAhead(remindOn: ["2026-12-05"]) }
        #expect(n.planned.isEmpty && !r.plansAhead)
    }

    // MARK: overdue

    @Test func anOverdueDeadlineIsRemindedOfOnceAtTheNextNine() async {
        let r = await on()
        let late = DeadlinesAhead([.init(key: "k", date: "2026-11-28"), .init(key: "today", date: "2026-11-30")])
        await r.planAhead { late }
        #expect(n.planned == ["2026-12-01"], "noon: tomorrow at nine; what is due today is not overdue")
        r.now = { Self.at(20) }
        await r.planAhead { late }
        #expect(n.planned == ["2026-12-01"])
        r.now = { Self.at(8, day: 1, month: 12) }
        await r.planAhead { DeadlinesAhead([.init(key: "k", date: "2026-11-28")]) }
        #expect(n.planned == ["2026-12-01"], "still to come")
        for (hour, day) in [(12, 1), (8, 2), (12, 2), (12, 9)] {
            r.now = { Self.at(hour, day: day, month: 12) }
            await r.planAhead { DeadlinesAhead([.init(key: "k", date: "2026-11-28")]) }
            #expect(n.planned.isEmpty, "never again")
        }
        // another one is new
        await r.planAhead { DeadlinesAhead([.init(key: "k", date: "2026-11-28"), .init(key: "x", date: "2026-12-08")]) }
        #expect(n.planned == ["2026-12-10"])
        await r.planAhead { DeadlinesAhead([.init(key: "k", date: "2026-11-28")]) }
        #expect(n.planned.isEmpty, "the new one is done")
    }

    /// the detailed reminders and the planned ones: neither a key nor an amount in anything stored, nor in a notification's name
    @Test func nothingStoredHoldsAKeyOrAnAmount() async throws {
        let key = "ws:12:2026-12-02:deadline:96.00EUR", over = "ws:14:2026-11-28:deadline:148.90GBP"
        let all = try JSONDecoder().decode(Deadlines.self, from: Data("""
        {"today":"2026-11-30","deadlines":[{"key":"\(key)","date":"2026-12-02","state":"soon","days":2,"sender":"Tax office","amount":"96,00 EUR"},
        {"key":"\(over)","date":"2026-11-28","state":"overdue","days":-2,"sender":"Harbour","amount":"148,90 GBP"}]}
        """.utf8))
        let r = reminders(all, ahead: { DeadlinesAhead([.init(key: over, date: "2026-11-28"), .init(key: key, date: "2026-12-02", remindOn: ["2026-12-01"])]) })
        await r.set(true)
        #expect(n.shown.count == 2 && n.planned == ["2026-12-01"])
        let own = prefs.dictionaryRepresentation().filter { $0.key.lowercased().contains("remind") || $0.key == "hintsAhead" }
        #expect(own.count >= 4 && (own["reminded"] as? [String: String])?.count == 2)
        let stored = "\(own) \(n.shown.map(\.id))"
        for word in ["ws:", "deadline:", "EUR", "GBP", "96.00", "148.90", "96,00", "148,90", "Tax", "Harbour"] {
            #expect(!stored.contains(word), "\(word)")
        }
        await r.check()
        #expect(n.shown.count == 2, "still known as shown today")
    }

    @Test func rawKeysOfAnOlderVersionGoAtStart() async throws {
        let known = Reminders.hash("known")
        prefs.set(true, forKey: "reminders")
        prefs.set(["ws:12:2026-12-02:deadline:96.00EUR": "2026-11-30", known: "2026-11-30"], forKey: "reminded")
        _ = reminders()
        #expect(prefs.dictionary(forKey: "reminded") as? [String: String] == [known: "2026-11-30"])
        #expect(n.removed == ["ws:12:2026-12-02:deadline:96.00EUR"], "its notification had the key as its name")
        _ = reminders()
        #expect(n.removed.count == 1)
    }

    @Test func noKeyIsStoredAsItIs() async {
        let r = await on()
        await r.planAhead { DeadlinesAhead([.init(key: "ws:12:2026-11-28:deadline:96.00EUR", date: "2026-11-28", remindOn: ["2026-12-05"])]) }
        let stored = prefs.dictionary(forKey: "remindersOverdue") as? [String: String]
        #expect(stored?.count == 1 && stored?.values.first == "2026-12-01" && stored?.keys.first?.count == 64)
        #expect(!"\(prefs.dictionaryRepresentation())".contains("96.00EUR"))
    }

    @Test func anOverdueDeadlineBeforeNineComesToday() async {
        let r = await on()
        r.now = { Self.at(8) }
        await r.planAhead { DeadlinesAhead([.init(key: "k", date: "2026-11-28")]) }
        #expect(n.planned == ["2026-11-30"])
    }

    @Test func atNineOnTheGregorianDay() throws {
        let request = try #require(SystemNotifier.request("2026-12-05", title: "t", body: "b"))
        let trigger = try #require(request.trigger as? UNCalendarNotificationTrigger)
        let at = trigger.dateComponents
        #expect(request.identifier == "ahead:2026-12-05" && !trigger.repeats)
        #expect(at.calendar?.identifier == .gregorian && at.year == 2026 && at.month == 12 && at.day == 5 && at.hour == 9 && at.minute == 0)
        #expect(at.timeZone == nil, "nine where the phone is then")
        #expect(SystemNotifier.request("2026-02-31", title: "t", body: "b") == nil)
    }

    /// what the plan follows: each time the PC told its deadlines or changed one, not when they are only counted again
    @Test func thePlanFollowsEachReadOfThePC() async {
        let service = FakeChat()
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!, onUnpaired: {})
        var reads = 0
        pc.onRead = { reads += 1 }
        await pc.loadDeadlines()
        #expect(reads == 1)
        pc.dayChanged()
        #expect(reads == 1)
        if let d = pc.deadlines?.first { await pc.setDone(d, true) }
        #expect(reads == 2)
        await pc.refreshDeadlines()
        #expect(reads == 3)
        service.deadlinesFail = .unreachable
        await pc.loadDeadlines()
        #expect(reads == 3)
    }

    // MARK: help

    private func deadlines() throws -> Deadlines {
        try JSONDecoder().decode(Deadlines.self, from: Data(#"""
        {"today":"2026-11-30","deadlines":[{"key":"soon","date":"2026-12-02","state":"soon","days":2,"sender":"Tax office"}]}
        """#.utf8))
    }

    private func reminders(_ deadlines: Deadlines? = nil, ahead: (@Sendable () async throws -> DeadlinesAhead?)? = nil) -> Reminders {
        let r = Reminders(prefs: prefs, notifier: n, read: { deadlines }, schedule: {}, cancel: {})
        r.readAhead = ahead
        r.now = { Self.at(12) }
        return r
    }

    private func on() async -> Reminders {
        let r = reminders()
        await r.set(true)
        return r
    }

    /// 30 November 2026 at this hour, where the phone is
    nonisolated private static func at(_ hour: Int, day: Int = 30, month: Int = 11) -> Date {
        Calendar(identifier: .gregorian).date(from: DateComponents(year: 2026, month: month, day: day, hour: hour))!
    }
}

private extension DeadlinesAhead {
    /// one deadline far ahead with these reminder days
    init(remindOn: [String], hintsFrom: [String] = []) {
        self.init([.init(key: "far", date: "2099-12-31", remindOn: remindOn)], hintsFrom: hintsFrom)
    }
}
