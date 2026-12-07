import Foundation
import Testing
@testable import StarkLLM

/// The app lock without a sensor
@MainActor
struct LockTests {
    @Test func offNothingIsHidden() {
        let lock = AppLock(prefs: prefs(), check: FakeCheck())
        lock.willLeave()
        lock.left()
        lock.cameBack()
        #expect(!lock.hides && !lock.isOn)
    }

    @Test func turningItOnAndOffIsConfirmed() async {
        let check = FakeCheck(), defaults = prefs()
        let lock = AppLock(prefs: defaults, check: check)
        check.answer = false
        await lock.set(true)
        #expect(!lock.isOn && check.asked == 1)
        check.answer = true
        await lock.set(true)
        #expect(lock.isOn && !lock.locked)
        check.answer = false
        await lock.set(false)
        #expect(lock.isOn)
        #expect(AppLock(prefs: defaults, check: check).locked, "the next start is locked")
        check.answer = true
        await lock.set(false)
        #expect(!lock.isOn && !AppLock(prefs: defaults, check: check).locked)
    }

    @Test func atTheStartItAsksOnceByItself() async {
        let check = FakeCheck()
        check.answer = false
        let lock = AppLock(prefs: prefs(on: true), check: check)
        #expect(lock.locked && lock.hides)
        await lock.unlockByItself()
        await lock.unlockByItself()
        #expect(lock.locked && check.asked == 1, "after Cancel only the button asks")
        check.answer = true
        await lock.unlock()
        #expect(!lock.hides)
    }

    @Test func coveredInTheAppSwitcherAndLockedAfterHalfAMinute() async {
        let check = FakeCheck()
        var time = ContinuousClock.now
        let lock = AppLock(prefs: prefs(on: true), check: check, now: { time })
        await lock.unlock()

        // the app switcher, Control Center, the question for Face ID: covered, not locked
        lock.willLeave()
        #expect(lock.hides && !lock.locked)
        lock.cameBack()
        #expect(!lock.hides)

        lock.willLeave()
        lock.left()
        time += .seconds(29)
        lock.cameBack()
        #expect(!lock.hides)

        lock.willLeave()
        lock.left()
        time += .seconds(31)
        #expect(lock.hides)
        lock.cameBack()
        #expect(lock.locked)
        await lock.unlockByItself()
        #expect(!lock.locked && check.asked == 2)
    }

    @Test func theTimeOfAFirstLeavingCounts() async {
        var time = ContinuousClock.now
        let lock = AppLock(prefs: prefs(on: true), check: FakeCheck(), now: { time })
        await lock.unlock()
        lock.left()
        time += .seconds(20)
        lock.left()
        time += .seconds(20)
        lock.cameBack()
        #expect(lock.locked)
    }

    @Test func withoutAPasscodeItStaysLocked() async {
        let check = FakeCheck()
        check.isAvailable = false
        check.answer = false
        let lock = AppLock(prefs: prefs(on: true), check: check)
        await lock.unlock()
        #expect(lock.locked && !lock.available)
    }

    private func prefs(on: Bool = false) -> UserDefaults {
        let p = UserDefaults(suiteName: UUID().uuidString)!
        if on { p.set(true, forKey: "appLock") }
        return p
    }
}

final class FakeCheck: PersonCheck, @unchecked Sendable {
    private let lock = NSLock()
    private var _asked = 0
    var isAvailable = true
    var answer = true
    var available: Bool { isAvailable }
    var asked: Int { lock.withLock { _asked } }
    func confirm(_ reason: String) async -> Bool {
        lock.withLock { _asked += 1 }
        return answer
    }
}
