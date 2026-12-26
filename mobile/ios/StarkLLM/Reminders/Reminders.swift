import BackgroundTasks
import CryptoKit
import Foundation
import Observation
import StarkCore
import UserNotifications

/// One reminder as the notification shows it
struct Reminder: Equatable, Sendable {
    var id: String
    var title: String
    var body: String
    /// without a sound or a banner: today's planned reminder has already called the user
    var quiet = false
}

/// The notifications of iOS; the tests use a stand-in
protocol Notifier: Sendable {
    func ask() async -> Bool
    func allowed() async -> Bool
    func show(_ reminder: Reminder) async
    func remove(_ ids: [String])
    /// what is shown goes; what is planned stays
    func clear()
    /// one reminder at nine on each of these days (yyyy-MM-dd) and on no other: iOS shows them without the app and the PC
    func plan(_ days: [String], title: String, body: String) async
    /// planned reminders of these days that are shown already go
    func removePlanned(shown days: [String])
    /// nothing is planned any more
    func cancelPlanned()
}

/// Deadline reminders without a push service (the Android app's Reminders.kt): off by default. Now and then iOS lets the
/// app ask the paired PC at home for its deadlines; what is overdue, due today or within a week is shown, once a day per
/// deadline. Best effort: iOS decides when, and while the device is locked the token cannot be read, so nothing happens.
/// So each time the PC is read, its reminder days of the next 30 days are planned with iOS as well (`planAhead`): these come
/// at nine without the PC, at most one a day and without any contents. One whose time passes while the device is switched
/// off is shown by iOS as soon as it is on again (seen on iOS 27.3), so nothing is done about it here.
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

    private static let onKey = "reminders", remindedKey = "reminded", aheadKey = "remindersAhead", hintsKey = "hintsAhead"
    /// the day of each overdue deadline's one reminder
    private static let overdueKey = "remindersOverdue"
    /// planned reminders come at this hour of the phone's day
    nonisolated static let hour = 9
    /// iOS keeps at most 64 planned notifications of an app; the PC looks 30 days ahead
    static let mostDays = 31

    /// the PC's reminder days, for a check in the background
    var readAhead: (@Sendable () async throws -> DeadlinesAhead?)?
    /// the PC in use tells its reminder days (an older one does not)
    private(set) var plansAhead: Bool
    /// answers of the PC may come in another order than they were asked for: only a newer one replaces the plan
    @ObservationIgnored private var asked = 0
    @ObservationIgnored private var applied = 0

    init(prefs: UserDefaults = .standard, notifier: Notifier = SystemNotifier(), read: @escaping @Sendable () async -> Deadlines?,
         schedule: @escaping () -> Void = Reminders.submit, cancel: @escaping () -> Void = Reminders.withdraw) {
        self.prefs = prefs
        self.notifier = notifier
        self.read = read
        self.schedule = schedule
        self.cancel = cancel
        isOn = prefs.bool(forKey: Self.onKey)
        plansAhead = prefs.object(forKey: Self.aheadKey) != nil
        dropRawKeys()
    }

    /// Versions before stored the keys as they were, and the notifications had them as their names: these go. At most, a
    /// reminder of today comes once more.
    private func dropRawKeys() {
        let reminded = prefs.dictionary(forKey: Self.remindedKey) as? [String: String] ?? [:]
        let raw = reminded.keys.filter { !Self.isHash($0) }
        guard !raw.isEmpty else { return }
        prefs.set(reminded.filter { Self.isHash($0.key) }, forKey: Self.remindedKey)
        notifier.remove(raw.sorted())
    }

    static func live(store: LinkStore) -> Reminders {
        let reminders = Reminders(read: {
            if DemoChatService.isOn { return try? await DemoChatService().deadlines() }
            // locked: neither the list of PCs nor the token can be read
            guard let pc = store.current, let link = store.homeLink(to: pc) else { return nil }
            return await within(seconds: 20) { try? await link.deadlines() }
        })
        // iOS may run the app in the background without any screen: nothing here may depend on one
        reminders.readAhead = {
            guard !DemoChatService.isOn, let pc = store.current, let link = store.homeLink(to: pc) else { throw APIError(.unreachable) }
            let answer: Result<DeadlinesAhead?, any Error>? = await within(seconds: 8) {
                do { return .success(try await link.deadlinesAhead()) } catch { return .failure(error) }
            }
            guard let answer else { throw APIError(.noAnswer) }
            return try answer.get()
        }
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
        let rang = rangToday
        for d in Self.due(deadlines, reminded: reminded, now: now()).reversed() {
            guard isOn else { return }
            var reminder = Self.reminder(d, locked: locked())
            reminder.quiet = rang
            await notifier.show(reminder)
            reminded[Self.hash(d.key)] = deadlines.today
        }
        prefs.set(reminded, forKey: Self.remindedKey)
        // the deadlines themselves are shown: today's planned reminder says nothing more
        if !reminded.isEmpty, planned.contains(today) {
            notifier.removePlanned(shown: [today])
            if !rang { await replan(planned.filter { $0 != today }) }
        }
        if let readAhead { await planAhead(readAhead) }
    }

    // MARK: planned ahead

    /// The PC was read: its reminder days take the place of the ones planned before, so a deadline that is done, moved or
    /// gone has none any more. When the PC does not answer, the plan stays as it is.
    func planAhead(_ read: @Sendable () async throws -> DeadlinesAhead?) async {
        guard isOn else { return }
        asked += 1
        let mine = asked
        let answer: DeadlinesAhead?
        do { answer = try await read() } catch { return }
        guard isOn, mine > applied else { return }
        applied = mine
        // an older PC does not know the question
        guard let ahead = answer else { return dropPlan() }
        let today = today, late = isLate, rang = rangToday
        let overdue = overdueDays(ahead.deadlines, next: late ? Self.iso(dayHere(tomorrow)) : today)
        let days = Set(ahead.remindOn.filter { isoDay($0) != nil } + overdue)
        let shown = (prefs.dictionary(forKey: Self.remindedKey) as? [String: String] ?? [:]).values.contains(today)
        notifier.removePlanned(shown: planned.filter { $0 < today || !days.contains($0) })
        prefs.set(ahead.hintsFrom.filter { isoDay($0) != nil }.sorted(), forKey: Self.hintsKey)
        let next = days.filter { $0 > today || ($0 == today && !late && !shown) }.sorted().prefix(Self.mostDays)
        await replan(rang && days.contains(today) ? [today] + next : Array(next))
        plansAhead = isOn && prefs.object(forKey: Self.aheadKey) != nil
    }

    /// A deadline that is over and still open is reminded of once more, at the next nine o'clock, and never again: its day is
    /// kept for as long as the PC has it open, with the SHA-256 of its key.
    private func overdueDays(_ open: [DeadlinesAhead.Entry], next: String) -> [String] {
        let before = prefs.dictionary(forKey: Self.overdueKey) as? [String: String] ?? [:]
        var days: [String: String] = [:]
        for d in open where !d.key.isEmpty && isoDay(d.date) != nil && d.date < today {
            days[Self.hash(d.key)] = before[Self.hash(d.key)] ?? next
        }
        prefs.set(days, forKey: Self.overdueKey)
        return Array(days.values)
    }

    /// What is stored of a deadline's key, and what its notification is named with: a key can hold an amount
    static func hash(_ key: String) -> String {
        SHA256.hash(data: Data(key.utf8)).map { String(format: "%02x", $0) }.joined()
    }

    private static func isHash(_ text: String) -> Bool { text.wholeMatch(of: #/[0-9a-f]{64}/#) != nil }

    private var tomorrow: Date { Calendar(identifier: .gregorian).date(byAdding: .day, value: 1, to: now()) ?? now() + 86_400 }

    /// the days of the plan, today's also after it was shown
    private var planned: [String] { prefs.stringArray(forKey: Self.aheadKey) ?? [] }
    private var today: String { Self.iso(dayHere(now())) }
    private var isLate: Bool { Calendar(identifier: .gregorian).component(.hour, from: now()) >= Self.hour }
    /// today's planned reminder has been shown
    private var rangToday: Bool { isLate && planned.contains(today) }

    private func replan(_ days: [String]) async {
        prefs.set(days, forKey: Self.aheadKey)
        // while iOS takes one plan, a newer one may come: the newest has the last word
        var written: [String]
        repeat {
            written = planned
            let late = isLate, today = today
            await notifier.plan(written.filter { $0 > today || ($0 == today && !late) },
                                title: String(localized: "reminder_public_title"), body: String(localized: "reminder_public_text"))
        } while written != planned
        // switched off or unpaired meanwhile
        if !isOn || prefs.object(forKey: Self.aheadKey) == nil { notifier.cancelPlanned() }
    }

    #if DEBUG
    /// test builds only, `-StarkRemindAfter 60`: a planned reminder comes after so many seconds instead of at nine
    nonisolated static var rehearsal: Double? {
        let seconds = UserDefaults.standard.double(forKey: "StarkRemindAfter")
        return seconds > 0 ? seconds : nil
    }

    /// Switches the reminders on and plans one from a PC's answer with a sender and an amount, to look at it on the lock screen
    func rehearse() async {
        guard Self.rehearsal != nil else { return }
        await set(true)
        let day = Self.iso(dayHere(now() + 86_400))
        await planAhead {
            try JSONDecoder().decode(DeadlinesAhead.self, from: Data("""
            {"deadlines":[{"key":"k","date":"\(day)","sender":"Harbour Services Ltd","amount":"96,00 EUR","title":"Contract",
            "filename":"contract.pdf","done":false,"remind_on":["\(day)"]}],"hints":[]}
            """.utf8))
        }
    }
    #endif

    private func dropPlan() {
        plansAhead = false
        prefs.removeObject(forKey: Self.aheadKey)
        for key in [Self.hintsKey, Self.overdueKey] { prefs.removeObject(forKey: key) }
        notifier.cancelPlanned()
    }

    static func iso(_ day: DateComponents) -> String {
        String(format: "%04d-%02d-%02d", locale: Locale(identifier: "en_US_POSIX"), day.year ?? 0, day.month ?? 0, day.day ?? 0)
    }

    /// the app lock was switched on: reminders that are there with their contents go
    func hideShown() { notifier.clear() }

    /// a deadline was done, or is gone on the PC: its reminder does not stay among the notifications
    func settle(_ now: [Deadline]) {
        let open = Set(now.filter { !$0.done }.map { Self.hash($0.key) })
        let settled = (prefs.dictionary(forKey: Self.remindedKey) ?? [:]).keys.filter { !open.contains($0) }
        if !settled.isEmpty { notifier.remove(settled.sorted()) }
    }

    /// the PC was unpaired, or the reminders were switched off
    func forget() {
        prefs.removeObject(forKey: Self.remindedKey)
        applied = asked      // an answer still on its way comes too late
        dropPlan()
        notifier.clear()
    }

    /// today, this week and overdue for at most two weeks, counted on this phone from their dates, most pressing first; not
    /// those shown today already
    static func due(_ all: Deadlines, reminded: [String: String], now: Date = Date()) -> [Deadline] {
        openDeadlines(all.deadlines, now: now).filter(\.isPressing).prefix(most)
            .filter { reminded[hash($0.key)] != all.today }
    }

    static func reminder(_ d: Deadline, locked: Bool) -> Reminder {
        if locked { return Reminder(id: hash(d.key), title: String(localized: "reminder_public_title"), body: String(localized: "reminder_public_text")) }
        let when = d.relativeText
        return Reminder(id: hash(d.key), title: L.line("\(when.prefix(1).uppercased() + when.dropFirst()): \(d.shownTitle)"), body: d.text)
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
        if reminder.quiet { content.interruptionLevel = .passive }
        try? await UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: "deadline:" + reminder.id, content: content, trigger: nil))
    }

    func remove(_ ids: [String]) {
        UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: ids.map { "deadline:" + $0 })
    }

    func clear() { UNUserNotificationCenter.current().removeAllDeliveredNotifications() }

    private static let ahead = "ahead:"

    func plan(_ days: [String], title: String, body: String) async {
        let center = UNUserNotificationCenter.current()
        let requests = days.compactMap { Self.request($0, title: title, body: body) }
        let ids = Set(requests.map(\.identifier))
        let old = await center.pendingNotificationRequests().map(\.identifier)
        center.removePendingNotificationRequests(withIdentifiers: old.filter { $0.hasPrefix(Self.ahead) && !ids.contains($0) })
        for request in requests { try? await center.add(request) }     // one with the same name is replaced
    }

    func removePlanned(shown days: [String]) {
        UNUserNotificationCenter.current().removeDeliveredNotifications(withIdentifiers: days.map { Self.ahead + $0 })
    }

    /// only the planned ones wait: the others are shown at once
    func cancelPlanned() { UNUserNotificationCenter.current().removeAllPendingNotificationRequests() }

    /// the reminder of one day, at nine wherever the phone is then; the day is Gregorian whatever calendar the phone uses
    static func request(_ day: String, title: String, body: String) -> UNNotificationRequest? {
        guard var at = isoDay(day) else { return nil }
        at.calendar = Calendar(identifier: .gregorian)
        at.hour = Reminders.hour
        at.minute = 0
        #if DEBUG
        if let soon = Reminders.rehearsal {
            at = Calendar(identifier: .gregorian).dateComponents([.calendar, .year, .month, .day, .hour, .minute, .second], from: Date() + soon)
        }
        #endif
        let content = UNMutableNotificationContent()
        content.title = title
        content.body = body
        content.categoryIdentifier = category
        return UNNotificationRequest(identifier: ahead + day, content: content,
                                     trigger: UNCalendarNotificationTrigger(dateMatching: at, repeats: false))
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
