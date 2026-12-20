import Foundation

/// The groups of the chat list in the side menu (the Android app's `ChatList.kt`): pinned first, then by the day the
/// chats began
public enum ChatDay: String, CaseIterable, Sendable { case pinned, today, yesterday, earlier }

/// The time a chat began. The PC writes it in UTC ("2026-12-14T21:40:05.123456", sometimes with a "Z"). nil: a time the
/// app cannot read.
func chatBegan(_ createdAt: String) -> Date? {
    let text = createdAt.trimmingCharacters(in: .whitespaces).replacingOccurrences(of: " ", with: "T")
    let format = DateFormatter()
    format.locale = Locale(identifier: "en_US_POSIX")
    format.calendar = Calendar(identifier: .gregorian)
    format.timeZone = TimeZone(identifier: "UTC")
    format.dateFormat = "yyyy-MM-dd'T'HH:mm:ss"
    return format.date(from: String(text.prefix(19)))
}

/// The chats of one workspace, grouped, the newest first in each group; `query` keeps the chats whose title, as it is
/// `shown`, contains it.
/// Empty groups are left out. The day is the one in `timeZone`: a chat begun at 00:30 in Berlin is "today" there.
public func chatGroups(_ chats: [ChatSummary], query: String = "", now: Date = Date(),
                       timeZone: TimeZone = .current, shown: (String) -> String = { $0 }) -> [(day: ChatDay, chats: [ChatSummary])] {
    let wanted = query.trimmingCharacters(in: .whitespacesAndNewlines)
    var calendar = Calendar(identifier: .gregorian)
    calendar.timeZone = timeZone
    let today = calendar.startOfDay(for: now)
    let yesterday = calendar.date(byAdding: .day, value: -1, to: today) ?? today
    var groups: [ChatDay: [(Date, ChatSummary)]] = [:]
    for chat in chats where wanted.isEmpty || shown(chat.title).localizedStandardContains(wanted) {
        let began = chatBegan(chat.createdAt)
        let day: ChatDay = if chat.pinned { .pinned } else if let began, began >= today { .today } else if let began, began >= yesterday { .yesterday } else { .earlier }
        groups[day, default: []].append((began ?? .distantPast, chat))
    }
    return ChatDay.allCases.compactMap { day in
        groups[day].map { found in (day, found.sorted { ($0.0, $0.1.id) > ($1.0, $1.1.id) }.map(\.1)) }
    }
}
