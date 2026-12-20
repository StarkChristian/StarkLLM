import Foundation
import StarkCore

/// What the home-screen widget shows, written by the app into the App Group: a widget cannot reach the PC. Only what it
/// shows, and with the app lock on only how many deadlines are open: not their senders, amounts or dates.
struct WidgetData: Codable, Equatable, Sendable {
    struct Item: Codable, Equatable, Sendable, Identifiable {
        var key: String
        var date: String
        var what: String
        /// overdue or due today when the app wrote it; the widget counts it again from the date (`WidgetData.items(on:)`)
        var urgent: Bool
        var id: String { key }
    }

    var count: Int
    /// nil: the app lock is on
    var items: [Item]?
    /// the user's calendar: the widget cannot read the app's settings
    var calendar: String?

    static let kind = "com.starkllm.app.deadlines"
    static let openDeadlines = URL(string: "starkllm://deadlines")!
    static let shown = 3

    init(count: Int, items: [Item]?) {
        self.count = count
        self.items = items
    }

    init(_ all: [Deadline], locked: Bool, calendar choice: CalendarChoice = .current, now: Date = Date(),
         timeZone: TimeZone = .current) {
        calendar = choice.rawValue
        let open = StarkCore.openDeadlines(all, now: now, timeZone: timeZone)
        count = open.count
        items = locked ? nil : open.prefix(Self.shown).map {
            Item(key: $0.key, date: $0.date, what: $0.shownTitle, urgent: $0.state == "overdue" || $0.state == "today")
        }
    }
}

extension WidgetData {
    /// The lines for the day of `now`, counted again from their dates and in the order of that day: the widget runs without the
    /// app, and what the file said yesterday may not be true any more. A date that cannot be read keeps what the file says.
    func items(on now: Date, timeZone: TimeZone = .current) -> [Item]? {
        guard let items else { return nil }
        let counted = items.map { Deadline(key: $0.key, date: $0.date, state: $0.urgent ? "today" : "upcoming") }
        var lines: [Item] = []
        for d in StarkCore.openDeadlines(counted, now: now, timeZone: timeZone) {
            guard var line = items.first(where: { $0.key == d.key }) else { continue }
            line.urgent = d.state == "overdue" || d.state == "today"
            lines.append(line)
        }
        return lines
    }

    /// When the widget is drawn: now, and just after each of the next midnights (this phone's time zone, summer time included),
    /// so that the lines change without the app
    static func entryDates(from now: Date, calendar: Calendar = .current, midnights: Int = 7) -> [Date] {
        let next = calendar.startOfDay(for: now)
        var dates = [now]
        for n in 1...midnights {
            if let midnight = calendar.date(byAdding: .day, value: n, to: next) { dates.append(midnight.addingTimeInterval(1)) }
        }
        return dates
    }
}

/// The file in the App Group's container
struct WidgetFile: Sendable {
    /// nil: there is no App Group (it is missing from the signature); the widget then stays empty
    let url: URL?

    static var shared: WidgetFile {
        WidgetFile(url: AppGroup.directory?
            .appendingPathComponent("deadlines-widget.json"))
    }

    func read() -> WidgetData? {
        guard let url, let data = try? Data(contentsOf: url) else { return nil }
        return try? JSONDecoder().decode(WidgetData.self, from: data)
    }

    /// true: something changed. nil removes the file.
    func write(_ new: WidgetData?) -> Bool {
        guard let url, new != read() || (new == nil && FileManager.default.fileExists(atPath: url.path)) else { return false }
        guard let new else {
            try? FileManager.default.removeItem(at: url)
            return true
        }
        do {
            // the widget is drawn again while the device is locked, but not before its first unlock
            try JSONEncoder().encode(new).write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
            var file = url
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            try file.setResourceValues(values)
            return true
        } catch {
            // what is there may be more than the widget may show now
            try? FileManager.default.removeItem(at: url)
            return true
        }
    }
}
