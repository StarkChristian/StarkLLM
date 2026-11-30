import Foundation
import LocalAuthentication
import Observation

/// Asks for Face ID, Touch ID or the device's passcode; the tests use a stand-in
protocol PersonCheck: Sendable {
    /// a passcode is set on this device
    var available: Bool { get }
    func confirm(_ reason: String) async -> Bool
}

struct DeviceOwnerCheck: PersonCheck {
    var available: Bool { LAContext().canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) }

    func confirm(_ reason: String) async -> Bool {
        (try? await LAContext().evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason)) ?? false
    }
}

/// The app lock (the Android app's): on, the app asks at its start and after half a minute in the background, and its
/// content is covered while it is not in front (the app switcher). iOS cannot forbid screenshots.
@MainActor @Observable
final class AppLock {
    private(set) var isOn: Bool
    private(set) var locked: Bool
    private(set) var covered = false
    private(set) var asking = false

    /// the lock was switched on or off (the widget)
    var onSwitch: ((Bool) -> Void)?

    private let prefs: UserDefaults
    private let check: PersonCheck
    private let now: () -> ContinuousClock.Instant
    private var leftAt: ContinuousClock.Instant?
    /// the question came up by itself for this lock: after "Cancel" only the button asks again
    private var asked = false

    static let grace = Duration.seconds(30)
    private static let key = "appLock"

    /// for what runs without the app's screens (the reminders)
    static var isSwitchedOn: Bool { UserDefaults.standard.bool(forKey: key) }

    /// `now` goes on while the device sleeps
    init(prefs: UserDefaults = .standard, check: PersonCheck = DeviceOwnerCheck(),
         now: @escaping () -> ContinuousClock.Instant = { ContinuousClock.now }) {
        self.prefs = prefs
        self.check = check
        self.now = now
        let on = prefs.bool(forKey: Self.key)
        isOn = on
        locked = on
    }

    /// the content must not be seen
    var hides: Bool { locked || covered }

    var available: Bool { check.available }

    /// Both ways are confirmed: on, so nobody is locked out by a sensor that does not work; off, so nobody else does it
    func set(_ on: Bool) async {
        guard on != isOn, await ask() else { return }
        prefs.set(on, forKey: Self.key)
        isOn = on
        if !on { covered = false }
        onSwitch?(on)
    }

    /// Face ID, Touch ID or the passcode opens the app; without a passcode on the device it stays locked
    func unlock() async {
        guard locked, await ask() else { return }
        locked = false
    }

    func unlockByItself() async {
        guard locked, !asked else { return }
        asked = true
        await unlock()
    }

    private func ask() async -> Bool {
        guard !asking else { return false }
        asking = true
        defer { asking = false }
        return await check.confirm(String(localized: "confirm_action"))
    }

    // MARK: in front or not

    func willLeave() { if isOn { covered = true } }

    func left() {
        guard isOn else { return }
        covered = true
        if leftAt == nil { leftAt = now() }
    }

    func cameBack() {
        if isOn, let leftAt, now() - leftAt > Self.grace, !locked {
            locked = true
            asked = false
        }
        leftAt = nil
        covered = false
    }
}
