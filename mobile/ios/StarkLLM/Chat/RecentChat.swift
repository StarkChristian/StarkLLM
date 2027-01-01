import StarkCore

/// A chat with the workspace it belongs to (the home screen's "Recent")
struct RecentChat: Identifiable, Equatable, Sendable {
    let workspace: Workspace
    let chat: ChatSummary
    var id: Int { chat.id }
}

extension PCModel {
    /// The workspaces whose chats Recent reads, at most 8: the chosen one always, then the newest others. The PC lists
    /// workspaces oldest first, so taking the first 8 left out the chats of every newer one (#672; Android #673).
    nonisolated static func recentSources(_ workspaces: [Workspace], chosen: Int?) -> [Workspace] {
        let mine = workspaces.filter { $0.id == chosen }
        let others = workspaces.filter { $0.id != chosen }.sorted { $0.id > $1.id }
        return Array((mine + others).prefix(8))
    }
}
