import Foundation
import Testing
@testable import StarkCore

struct ChatDaysTests {
    private let berlin = TimeZone(identifier: "Europe/Berlin")!
    /// 19 December 2026, 01:30 in Berlin
    private let now = ISO8601DateFormatter().date(from: "2026-12-19T00:30:00Z")!

    private func chat(_ id: Int, _ title: String, _ createdAt: String, pinned: Bool = false) -> ChatSummary {
        ChatSummary(id: id, title: title, pinned: pinned, createdAt: createdAt)
    }

    private func ids(_ groups: [(day: ChatDay, chats: [ChatSummary])]) -> [String: [Int]] {
        Dictionary(uniqueKeysWithValues: groups.map { ($0.day.rawValue, $0.chats.map(\.id)) })
    }

    @Test func theDayIsTheOneOnThisDevice() {
        // 23:40 UTC is 00:40 of the next day in Berlin
        let groups = chatGroups([chat(1, "a", "2026-12-18T23:40:05.123456"), chat(2, "b", "2026-12-18T22:10:00Z"),
                                 chat(3, "c", "2026-12-17T22:59:59"), chat(4, "d", "2026-12-18 23:59:00")], now: now, timeZone: berlin)
        #expect(groups.map(\.day) == [.today, .yesterday, .earlier])
        #expect(ids(groups) == ["today": [4, 1], "yesterday": [2], "earlier": [3]])
    }

    @Test func pinnedChatsComeFirstAndUnreadableTimesAreEarlier() {
        let groups = chatGroups([chat(1, "a", "soon"), chat(2, "b", ""), chat(3, "c", "2025-01-01T10:00:00", pinned: true)], now: now, timeZone: berlin)
        #expect(groups.map(\.day) == [.pinned, .earlier])
        #expect(ids(groups) == ["pinned": [3], "earlier": [2, 1]])
    }

    @Test func theSearchIgnoresCaseAndAccents() {
        let chats = [chat(1, "Electricity bill", ""), chat(2, "Gebühren", "")]
        #expect(ids(chatGroups(chats, query: " BILL ", now: now)) == ["earlier": [1]])
        #expect(ids(chatGroups(chats, query: "gebuhr", now: now)) == ["earlier": [2]])
        #expect(chatGroups(chats, query: "rent", now: now).isEmpty)
    }
}
