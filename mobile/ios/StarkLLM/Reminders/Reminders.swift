import BackgroundTasks
import Foundation
import Observation
import StarkCore
import UserNotifications

/// One reminder as the notification shows it
struct Reminder: Equatable, Sendable {
    var id: String
    var title: String
    var body: String
}

/// The notifications of iOS; the tests use a stand-in
protocol Notifier: Sendable {
    func ask() async -> Bool
    func allowed() async -> Bool
    func show(_ reminder: Reminder) async
    func remove(_ ids: [String])
    func clear()
}

/// Deadline reminders without a push service (the Android app's Reminders.kt): off by default. Now and then iOS lets the
/// app ask the paired PC at home for its deadlines; what is overdue, due today or within a week is shown, once a day per
/// deadline. Best effort: iOS decides when, and while the device is locked the token cannot be read, so nothing happens.
@MainActor @Observable
final class Reminders {
    nonisolated static let taskID = "com.starkllm.app.deadlines"
    static let every: TimeInterval = 3 * 3600
    static let most = 5

    private(set) var isOn: Bool
    /// notifications are not allowed
    var denied = false

    private let prefs: UserDefaults
    private let notifier: Notifier
    private let read: @Sendable () async -> Deadlines?
    private let schedule: () -> Void
    private let cancel: () -> Void
    /// the deadlines that were read: the widget
    var onDeadlines: (([Deadline]) -> Void)?
    /// the clock of this phone (a test sets another)
    var now: () -> Date = { Date() }
    /// whether the app lock is on: then a notification shows no contents
    var locked: () -> Bool = { false }

    private static let onKey = "reminders", remindedKey = "reminded"

    init(prefs: UserDefaults = .standard, notifier: Notifier = SystemNotifier(), read: @escaping @Sendable () async -> Deadlines?,
         schedule: @escaping () -> Void = Reminders.submit, cancel: @escaping () -> Void = Reminders.withdraw) {
        self.prefs = prefs
        self.notifier = notifier
        self.read = read
        self.schedule = schedule
        self.cancel = cancel
        isOn = prefs.bool(forKey: Self.onKey)
    }

    static func live(store: LinkStore) -> Reminders {
        let reminders = Reminders(read: {
            if DemoChatService.isOn { return try? await DemoChatService().deadlines() }
            // locked: neither the list of PCs nor the token can be read
            guard let pc = store.current, let link = store.homeLink(to: pc) else { return nil }
            return await within(seconds: 20) { try? await link.deadlines() }
        })
        // iOS may run the app in the background without any screen: nothing here may depend on one
        reminders.locked = { AppLock.isSwitchedOn }
        reminders.onDeadlines = { WidgetFeed().update($0, locked: AppLock.isSwitchedOn) }
        return reminders
    }

    func set(_ on: Bool) async {
        guard on != isOn else { return }
        if on, await !notifier.ask() {
            denied = true
            return
        }
        prefs.set(on, forKey: Self.onKey)
        isOn = on
        if on {
            schedule()
            await check()     // shows at once what is due
        } else {
            cancel()
            forget()
        }
    }

    /// iOS lets the app run: the next time is asked for first
    func run() async {
        guard isOn else { return }
        schedule()
        await check()
    }

    /// the app goes into the background
    func plan() { if isOn { schedule() } }

    func check() async {
        guard isOn, let deadlines = await read(), isOn else { return }
        onDeadlines?(deadlines.deadlines)
        settle(deadlines.deadlines)
        guard await notifier.allowed() else { return }
        var reminded = (prefs.dictionary(forKey: Self.remindedKey) as? [String: String] ?? [:]).filter { $0.value == deadlines.today }
        // the newest notification is on top: the most pressing one comes last (#573)
        for d in Self.due(deadlines, reminded: reminded, now: now()).reversed() {
            guard isOn else { return }
            await notifier.show(Self.reminder(d, locked: locked()))
            reminded[d.key] = deadlines.today
        }
        prefs.set(reminded, forKey: Self.remindedKey)
    }

    /// the app lock was switched on: reminders that are there with their contents go
    func hideShown() { notifier.clear() }

    /// a deadline was done, or is gone on the PC: its reminder does not stay among the notifications
    func settle(_ now: [Deadline]) {
        let open = Set(now.filter { !$0.done }.map(\.key))
        let settled = (prefs.dictionary(forKey: Self.remindedKey) ?? [:]).keys.filter { !open.contains($0) }
        if !settled.isEmpty { notifier.remove(settled.sorted()) }
    }

    /// the PC was unpaired, or the reminders were switched off
    func forget() {
        prefs.removeObject(forKey: Self.remindedKey)
        notifier.clear()
    }

    /// today, this week and overdue for at most two weeks, counted on this phone from their dates, most pressing first; not
    /// those shown today already
    static func due(_ all: Deadlines, reminded: [String: String], now: Date = Date()) -> [Deadline] {
        openDeadlines(all.deadlines, now: now).filter(\.isPressing).prefix(most)
            .filter { reminded[$0.key] != all.today }
    }

    static func reminder(_ d: Deadline, locked: Bool) -> Reminder {
        if locked { return Reminder(id: d.key, title: String(localized: "reminder_public_title"), body: String(localized: "reminder_public_text")) }
        let when = d.relativeText
        return Reminder(id: d.key, title: L.line("\(when.prefix(1).uppercased() + when.dropFirst()): \(d.shownTitle)"), body: d.text)
    }

    nonisolated static func submit() {
        let request = BGAppRefreshTaskRequest(identifier: taskID)
        request.earliestBeginDate = Date(timeIntervalSinceNow: 3 * 3600)
        try? BGTaskScheduler.shared.submit(request)
    }

    nonisolated static func withdraw() { BGTaskScheduler.shared.cancel(taskRequestWithIdentifier: taskID) }
}

/// The result, or nil after so many seconds: iOS gives a background refresh about 30 s, and connecting cannot be cut short
func within<T: Sendable>(seconds: Double, _ work: @escaping @Sendable () async -> T?) async -> T? {
    let (stream, done) = AsyncStream.makeStream(of: T?.self)
    let job = Task { done.yield(await work()) }
    let timer = Task {
        try? await Task.sleep(for: .seconds(seconds))
        done.yield(nil)
    }
    defer {
        job.cancel()
        timer.cancel()
    }
    for await first in stream { return first }
    return nil
}

struct SystemNotifier: Notifier {
    static let category = "deadline"

    func ask() async -> Bool {
        (try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound])) ?? false
    }

    func allowed() async -> Bool {
        let status = await UNUserNotificationCenter.current().notificationSettings().authorizationStatus
        return status == .authorized || status == .provisional
    }

    func show(_ reminder: Reminder) async {
        let content = UNMutableNotificationContent()
        content.title = reminder.title
        content.body = reminder.body
        content.categoryIdentifier = Self.category
        try? await UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: "deadline:" + reminder.id, content: content, trigger: nil))
    }

    func remove(_ ids: [String]) {
        UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: ids.map { "deadline:" + $0 })
    }

    func clear() {
        UNUserNotificationCenter.current().removeAllPendingNotificationRequests()
        UNUserNotificationCenter.current().removeAllDeliveredNotifications()
    }

    /// Where the user hides previews (by default while the device is locked), only this text is shown
    static func register() {
        UNUserNotificationCenter.current().setNotificationCategories([
            UNNotificationCategory(identifier: category, actions: [], intentIdentifiers: [],
                                   hiddenPreviewsBodyPlaceholder: String(localized: "reminder_public_text"), options: []),
        ])
    }
}

/// A tap on a reminder opens the deadlines; in front, a reminder is shown as well
@MainActor @Observable
final class ReminderTaps: NSObject, UNUserNotificationCenterDelegate {
    static let shared = ReminderTaps()
    private(set) var count = 0

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse) async {
        await MainActor.run { count += 1 }
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification) async -> UNNotificationPresentationOptions {
        [.banner, .list]
    }
}
