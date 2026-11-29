import Foundation
import Observation
import StarkCore
import StarkLink

/// A chat with the workspace it belongs to (the home screen's "Recent")
struct RecentChat: Identifiable, Equatable, Sendable {
    let workspace: Workspace
    let chat: ChatSummary
    var id: Int { chat.id }
}

/// The paired PC in use: whether it answers, its workspaces and chats, and the choices for asking (the Android app's
/// `AppViewModel.kt`, the parts for home and chat).
@MainActor @Observable
final class PCModel {
    let pc: PairedPC
    let service: ChatService
    private(set) var hello: Hello?
    private(set) var workspaces: [Workspace]?
    private(set) var recent: [RecentChat] = []
    private(set) var chats: [Int: [ChatSummary]] = [:]
    private(set) var deadlines: [Deadline]?
    private(set) var models: [String] = []
    private(set) var busy = false
    var notice: String?
    /// the chat whose answer is coming in: one at a time, and it goes on when its screen is left
    var answering: ChatModel?

    /// the document or photo that is being sent, one at a time
    var upload: UploadModel?

    var workspaceID: Int { didSet { prefs.set(workspaceID, forKey: key("workspace")) } }
    var model: String? { didSet { prefs.set(model, forKey: key("model")) } }
    var useKnowledgeBase: Bool { didSet { prefs.set(useKnowledgeBase, forKey: key("kb")) } }

    private let prefs: UserDefaults
    private let onUnpaired: () -> Void
    private var loads = 0
    /// kept as long as the model lives
    var networkWatch: NetworkWatch?

    init(pc: PairedPC, service: ChatService, prefs: UserDefaults = .standard, onUnpaired: @escaping () -> Void = {}) {
        self.pc = pc
        self.service = service
        self.prefs = prefs
        self.onUnpaired = onUnpaired
        workspaceID = prefs.integer(forKey: "ask.workspace.\(pc.id)")
        model = prefs.string(forKey: "ask.model.\(pc.id)")
        useKnowledgeBase = prefs.bool(forKey: "ask.kb.\(pc.id)")
    }

    /// the model of a paired PC with its real connection
    static func live(_ pc: PairedPC, store: LinkStore, onUnpaired: @escaping () -> Void) -> PCModel? {
        let box = WeakModel()
        guard let link = store.link(to: pc, onRoute: { route in Task { @MainActor in box.model?.routeChanged(route) } })
        else { return nil }
        let model = PCModel(pc: pc, service: link, onUnpaired: onUnpaired)
        box.model = model
        model.networkWatch = NetworkWatch(link)
        return model
    }

    @MainActor private final class WeakModel { weak var model: PCModel? }

    private func key(_ name: String) -> String { "ask.\(name).\(pc.id)" }

    var workspace: Workspace? { workspaces?.first { $0.id == workspaceID } ?? workspaces?.first }

    /// "ask" phones may ask; deleting a chat needs "work" or "manage"
    var canSend: Bool { hello?.level == "work" || hello?.level == "manage" }

    /// the PC answers: how it is reached, for the line under its name
    var connectionText: String {
        guard let hello else { return String(localized: busy ? "loading" : "not_connected") }
        switch hello.route {
        case .home: return String(localized: "connected")
        case .direct: return String(localized: "connected_away_direct")
        case .relay: return String(localized: "connected_away")
        }
    }

    func routeChanged(_ route: Route) {
        hello?.via = route.rawValue
        hello?.viaRelay = route == .relay
    }

    /// the pairing ends: nothing of this PC stays in the settings
    func forgetChoices() {
        answering?.stop()
        upload?.cancel()
        for name in ["workspace", "model", "kb"] { prefs.removeObject(forKey: key(name)) }
    }

    // MARK: loading

    private func request(_ block: () async throws -> Void) async {
        loads += 1
        busy = true
        notice = nil
        do {
            try await block()
        } catch {
            failed(error)
        }
        loads -= 1
        busy = loads > 0
    }

    func failed(_ error: Error) {
        if error is CancellationError || Task.isCancelled { return }
        let problem = (error as? APIError)?.problem ?? (error is DecodingError ? .server : .unreachable)
        notice = PairingModel.text(for: problem)
        if [.unreachable, .unreachableAway, .wrongPC].contains(problem) { hello = nil }
        // only the paired PC's own "not-paired" removes the pairing; another device at its address does not
        if problem.removesPairing { onUnpaired() }
    }

    func refresh() async {
        await request {
            let h = try await service.hello()
            hello = h
            guard h.signedIn else {
                notice = PairingModel.text(for: .notSignedIn)
                return
            }
            let list = try await service.workspaces()
            workspaces = list
            if let m = try? await service.models() { models = m }
            if let d = try? await service.deadlines() { deadlines = d.deadlines }
            await loadRecent()
        }
    }

    /// the newest chats of all workspaces (at most 8 workspaces are asked)
    func loadRecent() async {
        guard let workspaces else { return }
        let service = self.service
        let found = await withTaskGroup(of: [RecentChat].self) { group in
            for ws in workspaces.prefix(8) {
                group.addTask { ((try? await service.chats(workspaceID: ws.id)) ?? []).map { RecentChat(workspace: ws, chat: $0) } }
            }
            var all: [RecentChat] = []
            for await list in group { all += list }
            return all
        }
        recent = Array(found.sorted { $0.chat.createdAt > $1.chat.createdAt }.prefix(8))
    }

    func loadChats(_ workspace: Workspace) async {
        await request { chats[workspace.id] = try await service.chats(workspaceID: workspace.id) }
    }

    func delete(_ chat: ChatSummary, in workspace: Workspace) async {
        await request {
            try await service.deleteChat(chatID: chat.id)
            chats[workspace.id]?.removeAll { $0.id == chat.id }
            recent.removeAll { $0.chat.id == chat.id }
        }
    }

    // MARK: deadlines

    func loadDeadlines() async {
        await request { deadlines = try await service.deadlines().deadlines }
    }

    /// the deadline moves only after the PC agreed
    func setDone(_ d: Deadline, _ done: Bool) async {
        await request {
            do {
                try await service.setDeadlineDone(key: d.key, done: done)
            } catch {
                if let now = try? await service.deadlines() { deadlines = now.deadlines }     // the PC is the authority
                throw error
            }
            if let i = deadlines?.firstIndex(where: { $0.key == d.key }) { deadlines?[i].done = done }
        }
    }

    /// after a new document was read; without a notice when it does not work
    func refreshDeadlines() async {
        if let d = try? await service.deadlines() { deadlines = d.deadlines }
    }

    // MARK: sending documents and photos

    func send(_ file: UploadFile, to workspace: Workspace) {
        guard upload?.isSending != true else {
            file.delete()
            return
        }
        upload?.cancel()      // the one before was sent; the PC goes on reading it
        let next = UploadModel(name: file.name, workspace: workspace)
        upload = next
        next.start(file, pc: self)
    }

    // MARK: chats

    func newChat(in workspace: Workspace) -> ChatModel { ChatModel(pc: self, workspace: workspace) }

    /// the chat as it is on the PC; the one whose answer is coming in is shown as it stands
    func open(_ chat: ChatSummary, in workspace: Workspace) -> ChatModel {
        if let answering, answering.chatID == chat.id { return answering }
        return ChatModel(pc: self, workspace: workspace, chatID: chat.id, title: chat.title)
    }

    /// the language of the app: the PC answers in the language of the question, else in this one
    nonisolated static var language: String? {
        Bundle.main.preferredLocalizations.first.map { String($0.prefix { $0 != "-" }) }
    }
}
