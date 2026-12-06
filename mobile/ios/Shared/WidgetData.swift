import Foundation
import StarkCore

/// What the home-screen widget shows, written by the app into the App Group: a widget cannot reach the PC. Only what it
/// shows, and with the app lock on only how many deadlines are open: not their senders, amounts or dates.
struct WidgetData: Codable, Equatable, Sendable {
    struct Item: Codable, Equatable, Sendable, Identifiable {
        var key: String
        var date: String
        var what: String
        /// overdue or due today when the app last asked the PC
        var urgent: Bool
        var id: String { key }
    }

    var count: Int
    /// nil: the app lock is on
    var items: [Item]?
    /// the user's calendar: the widget cannot read the app's settings
    var calendar: String?

    static let group = "group.com.starkllm.app"
    static let kind = "com.starkllm.app.deadlines"
    static let openDeadlines = URL(string: "starkllm://deadlines")!
    static let shown = 3

    init(count: Int, items: [Item]?) {
        self.count = count
        self.items = items
    }

    init(_ all: [Deadline], locked: Bool, calendar choice: CalendarChoice = .current) {
        calendar = choice.rawValue
        let open = StarkCore.openDeadlines(all)
        count = open.count
        items = locked ? nil : open.prefix(Self.shown).map {
            Item(key: $0.key, date: $0.date, what: $0.eventTitle, urgent: $0.state == "overdue" || $0.state == "today")
        }
    }
}

/// The file in the App Group's container
struct WidgetFile: Sendable {
    /// nil: there is no App Group (it is missing from the signature); the widget then stays empty
    let url: URL?

    static var shared: WidgetFile {
        WidgetFile(url: FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: WidgetData.group)?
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
