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
    private(set) var hello: Hello? {
        didSet {
            if hello != nil { pcOffline = false; refusal = nil; otherDevice = false }
            if (hello == nil) != (oldValue == nil) { reachChanged() }
            // it is back (or not busy any more): an answer that was cut off on the screen is read again
            if hello?.signedIn == true, oldValue == nil || silent, let shownChat { Task { await shownChat.recover() } }
        }
    }
    /// the PC said it is fully offline (its privacy switch is not on "Connected"): until it answers again
    private(set) var pcOffline = false
    /// the PC is there and refuses everything for now (`Problem.refusesForNow`): until it answers again
    private(set) var refusal: Problem? { didSet { if refusal != oldValue { reachChanged() } } }
    /// StarkLLM on the PC is starting or stopped: its phone link answers "engine-not-ready" (Android: `engineDown`)
    var engineDown: Bool { refusal == .notReady }
    private(set) var workspaces: [Workspace]?
    /// the PC sent its workspaces since the app started; before that they are the kept ones (#668)
    private(set) var workspacesRead = false
    /// the PC is being asked whether it answers: "Connecting…", not an older "Connected" (#645)
    private(set) var checking = false
    private(set) var recent: [RecentChat] = []
    private(set) var chats: [Int: [ChatSummary]] = [:]
    private(set) var deadlines: [Deadline]? {
        didSet {
            guard let deadlines else { return }
            deadlinesKept = false
            kept?.update(pc.id) { $0.deadlines = deadlines }
            onDeadlines?(deadlines)
        }
    }
    /// the deadlines shown are the ones kept on this device, not the PC's answer
    private(set) var deadlinesKept = false
    /// the clock and the time zone of this phone (a test sets others)
    var now: () -> Date = { Date() }
    /// asked for every time: the user may travel while the app is open
    var timeZone: () -> TimeZone = { .current }
    /// the deadlines were read or changed (the widget)
    var onDeadlines: (([Deadline]) -> Void)?
    /// the PC has just told its deadlines, or changed one: the reminders are planned again
    var onRead: (() -> Void)?
    /// the newest documents, and how many the user has not seen on the PC
    private(set) var home: Home?
    private(set) var inboxCount: Int?
    private(set) var status: PCStatus?
    private(set) var engine: EngineStatus?
    /// the action on the PC that is running
    private(set) var actionRunning: String?
    private(set) var models: [String] = []
    private(set) var busy = false
    var notice: String? { didSet { if notice != oldValue { tryAgain = nil } } }
    /// what "Try again" on the notice does: the read the PC was too busy for
    private(set) var tryAgain: (@MainActor () async -> Void)?
    /// the PC took the last request and did not answer: it is there, what is shown stays
    private(set) var silent = false { didSet { if silent != oldValue { reachChanged() } } }
    /// At the PC's address only a certificate was met that is not the paired PC's: another device, StarkLLM installed anew,
    /// or a planned change of the certificate that this phone missed. The phone cannot tell these apart; pairing again helps
    /// with the last two.
    private(set) var otherDevice = false
    /// a short confirmation (not an error)
    var info: String?
    /// the questions that wait for this PC, oldest first
    private(set) var waiting: [QueuedQuestion] = []
    /// the waiting question that is being sent right now
    private(set) var queueSending: String?
    /// waiting questions the PC answered since the app was opened
    var answered: [Answered] = []
    /// the chat on the screen: an answer to one of its waiting questions is shown at once
    weak var shownChat: ChatModel?
    /// the chat whose answer is coming in: one at a time, and it goes on when its screen is left
    var answering: ChatModel?

    /// the document or photo that is being sent, one at a time
    var upload: UploadModel?
    /// the PC is writing down a dictation
    var transcribing = false

    var workspaceID: Int { didSet { prefs.set(workspaceID, forKey: key("workspace")) } }
    var model: String? { didSet { prefs.set(model, forKey: key("model")) } }
    var useKnowledgeBase: Bool { didSet { prefs.set(useKnowledgeBase, forKey: key("kb")) } }
    var useWebSearch: Bool { didSet { prefs.set(useWebSearch, forKey: key("web")) } }
    /// only a PC that says so searches the web for a phone, and not while it is fully offline
    var offersWebSearch: Bool { hello?.searchesWeb == true && !pcOffline }
    /// "Report this answer": a PC that keeps no reports is not asked to
    var offersReports: Bool { hello?.keepsReports == true && !pcOffline }

    private let prefs: UserDefaults
    private let onUnpaired: () -> Void
    private let queue: QuestionQueue?
    private let kept: KeptData?
    /// how long the PC may take to say hello, over all ways together
    private let helloLimit: Duration
    /// the day the PC was last read
    private var readOn: DateComponents?
    private let retryEvery: Duration
    /// how often an answer the PC goes on writing is read, and when that is given up (docs/phone-answer-api.md, 4)
    let pollEvery: Duration
    let pollLimit: Duration
    private var retry: Task<Void, Never>?
    /// The first pause between two quiet checks, and the longest (Android's ConnectionWatch.kt): a PC that goes away, comes
    /// back or removes this device shows within about 15 s while the app is open. One small hello each, never in the background.
    nonisolated static let firstCheck = Duration.seconds(10)
    nonisolated static let longestCheck = Duration.seconds(15)
    private let checkEvery: Duration
    private let checkLimit: Duration
    private let reportsEvery: Duration
    private let clock = ContinuousClock()
    private var reportsRead = ContinuousClock.now
    private var watching: Task<Void, Never>?
    private var pausing: Task<Void, Never>?
    private var changed = false
    private var active = true
    private var gone = false
    private var loads = 0
    /// kept as long as the model lives
    var networkWatch: NetworkWatch?

    init(pc: PairedPC, service: ChatService, prefs: UserDefaults = .standard, queue: QuestionQueue? = nil, reportsEvery: Duration = .seconds(60),
         kept: KeptData? = nil, helloLimit: Duration = .seconds(20), retryEvery: Duration = .seconds(30), pollEvery: Duration = .seconds(2), pollLimit: Duration = .seconds(120),
         checkEvery: Duration = PCModel.firstCheck, checkLimit: Duration = PCModel.longestCheck,
         onUnpaired: @escaping () -> Void = {}) {
        self.pc = pc
        self.queue = queue
        self.kept = kept
        self.helloLimit = helloLimit
        self.retryEvery = retryEvery
        self.pollEvery = pollEvery
        self.pollLimit = pollLimit
        self.checkEvery = checkEvery
        self.checkLimit = checkLimit
        self.reportsEvery = reportsEvery
        self.service = service
        self.prefs = prefs
        self.onUnpaired = onUnpaired
        workspaceID = prefs.integer(forKey: "ask.workspace.\(pc.id)")
        model = prefs.string(forKey: "ask.model.\(pc.id)")
        useKnowledgeBase = prefs.bool(forKey: "ask.kb.\(pc.id)")
        useWebSearch = prefs.bool(forKey: "ask.web.\(pc.id)")
        waiting = queue?.forPC(pc.id) ?? []
        showKept()
        waitForPC()
        watchConnection()
    }

    /// the model of a paired PC with its real connection
    static func live(_ pc: PairedPC, store: LinkStore, queue: QuestionQueue, kept: KeptData,
                     onUnpaired: @escaping () -> Void) -> PCModel? {
        let box = WeakModel()
        guard let link = store.link(to: pc, onRoute: { route in Task { @MainActor in box.model?.routeChanged(route) } })
        else { return nil }
        let model = PCModel(pc: pc, service: link, queue: queue, kept: kept, onUnpaired: onUnpaired)
        box.model = model
        model.networkWatch = NetworkWatch(link)
        return model
    }

    @MainActor private final class WeakModel { weak var model: PCModel? }

    private func key(_ name: String) -> String { "ask.\(name).\(pc.id)" }

    var workspace: Workspace? { workspaces?.first { $0.id == workspaceID } ?? workspaces?.first }

    /// "ask" phones may ask; deleting a chat needs "work" or "manage"
    var canSend: Bool { hello?.level == "work" || hello?.level == "manage" }

    var canManage: Bool { hello?.level == "manage" }

    /// the PC answered the last time it was asked, and is not being asked again just now
    var reachable: Bool { hello != nil && !checking && !silent }

    /// What was kept of this PC, until it answers. Not for what it said already in this run.
    private func showKept() {
        guard !workspacesRead, workspaces == nil || deadlines == nil, let old = kept?.read(pc.id) else { return }
        if workspaces == nil, let list = old.workspaces, !list.isEmpty { workspaces = list }
        if deadlines == nil, let list = old.deadlines {
            deadlines = counted(list)
            deadlinesKept = true
        }
    }

    /// The deadlines with their days and states counted from their dates and the phone's date, not the PC's number from an
    /// earlier day
    private func counted(_ list: [Deadline]) -> [Deadline] {
        let today = dayHere(now(), timeZone: timeZone())
        return list.map { $0.onDay(today) }
    }

    /// A new day (the app stayed open over midnight, came back, or the clock or time zone changed): counted again
    func dayChanged() {
        guard let list = deadlines else { return }
        let old = deadlinesKept
        deadlines = counted(list)
        deadlinesKept = old
    }

    /// the PC answers: how it is reached, for the line under its name
    var connectionText: String {
        if pcOffline { return String(localized: "connection_pc_offline_ios") }
        if checking { return String(localized: "pairing_progress") }
        if silent { return String(localized: "connection_busy") }
        if engineDown { return String(localized: "pc_engine_down") }
        if refusal == .tooManyTries { return String(localized: "pc_too_many_tries") }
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

    /// another PC is used now: nothing more is asked or sent here; its waiting questions go on waiting for it
    func retire() {
        gone = true
        retry?.cancel()
        stopWatching()
        onDeadlines = nil
        onRead = nil
        answering?.stop()
    }

    /// the pairing ends: nothing of this PC stays in the settings, and its waiting questions are dropped
    func forgetChoices() {
        gone = true
        retry?.cancel()
        stopWatching()
        queue?.removePC(pc.id)
        kept?.remove(pc.id)
        answering?.abandon()
        upload?.cancel()
        for name in ["workspace", "model", "kb"] { prefs.removeObject(forKey: key(name)) }
    }

    // MARK: loading

    /// `again`: what "Try again" does when the PC was silent
    private func request(again: (@MainActor () async -> Void)? = nil, _ block: () async throws -> Void) async {
        loads += 1
        busy = true
        notice = nil
        do {
            try await block()
            silent = false
        } catch {
            failed(error, again: again)
        }
        loads -= 1
        busy = loads > 0
    }

    /// nil when the PC refuses or fails it: the screen goes on without it. A PC that is silent is not asked for the next.
    private func optional<T: Sendable>(_ read: () async throws -> T) async throws -> T? {
        do { return try await read() } catch let error as APIError where error.problem == .noAnswer { throw error } catch {
            // not there: not "Connected" any more
            if let error = error as? APIError, error.keepsForLater { noAnswer(error.problem) }
            return nil
        }
    }

    func failed(_ error: Error, again: (@MainActor () async -> Void)? = nil) {
        if error is CancellationError || Task.isCancelled { return }
        let problem = (error as? APIError)?.problem ?? (error is DecodingError ? .server : .unreachable)
        notice = PairingModel.text(for: problem)
        noAnswer(problem)
        tryAgain = silent ? again : nil
        // only the paired PC's own "not-paired" removes the pairing; another device at its address does not, nor a late
        // answer to a PC model that is not in use any more (the same PC may be paired again meanwhile)
        if problem.removesPairing, !gone { onUnpaired() }
    }

    /// what a failed request says about the PC: not there, (silent) there and busy, or (refusal) there and refusing
    private func noAnswer(_ problem: Problem) {
        silent = problem == .noAnswer
        if [.unreachable, .unreachableAway, .wrongPC, .pcOffline, .notReady, .tooManyTries].contains(problem) {
            hello = nil
            refusal = problem.refusesForNow ? problem : nil
            otherDevice = problem == .wrongPC
            // what is shown is old now
            deadlinesOld()
        }
        if problem == .pcOffline { pcOffline = true } else if problem.refusesForNow { pcOffline = false }
    }

    /// they could not be read again: the list says so
    private func deadlinesOld() {
        if deadlines != nil { deadlinesKept = true }
    }

    func refresh() async {
        var read = false
        await request(again: { [weak self] in await self?.refresh() }) {
            let h = try await askHello()
            guard h.signedIn else {
                notice = PairingModel.text(for: .notSignedIn)
                return
            }
            let list = try await service.workspaces()
            workspaces = list
            workspacesRead = true
            readOn = dayHere(now(), timeZone: timeZone())
            kept?.update(pc.id) { $0.workspaces = list }
            if let m = try await optional(service.models) { models = m }
            if let h = try await optional(service.home) { home = h }
            if let n = try await optional(service.inboxCount) { inboxCount = n }
            if let d = try await optional(service.deadlines) {
                deadlines = counted(d.deadlines)
                read = true
                onRead?()
            }
            await loadRecent()
            Task { await sendWaiting() }
        }
        if !read, !Task.isCancelled { deadlinesOld() }       // also when the PC is there but silent
    }

    /// Asks the PC whether it answers, for at most `helloLimit` over all ways together; meanwhile it is "Connecting…"
    private func askHello() async throws -> Hello {
        checking = true
        defer { checking = false }
        let h = try await limited(helloLimit) { [service] in try await service.hello() }
        hello = h
        silent = false
        return h
    }

    /// asked before something says that the PC cannot be reached: nil when it answers, else what is wrong now
    func stillAway() async -> Error? {
        do {
            return try await askHello().signedIn ? nil : APIError(.notSignedIn)
        } catch {
            return error
        }
    }

    /// The app is open again: "Connected" from before may not be true any more (#645). A PC that answers is only asked for
    /// its hello; everything is read when it was away before, or on another day (the PC counts the deadlines).
    func checkConnection() async {
        guard !gone, !checking, !busy else { return }
        guard hello != nil, workspacesRead, readOn == dayHere(now(), timeZone: timeZone()) else { return await refresh() }
        do {
            _ = try await askHello()
            syncReports()
        } catch {
            let shown = notice
            failed(error, again: { [weak self] in await self?.refresh() })
            // nobody asked for this check: the line under the PC's name says it, no card comes up
            if !gone, !silent { notice = shown }
        }
    }

    // MARK: the quiet check while the app is open (Android's ConnectionWatch.kt, #645)

    /// The next pause: twice the one before; after a change the checks begin again with the shortest
    nonisolated static func nextPause(_ pause: Duration, changed: Bool, first: Duration, limit: Duration) -> Duration {
        changed ? first : min(pause * 2, limit)
    }

    /// Asks the PC again and again, quietly, while the app is open and nobody touches it
    private func watchConnection() {
        guard watching == nil, active, !gone else { return }
        watching = Task { [weak self, checkEvery, checkLimit] in
            var pause = checkEvery
            while !Task.isCancelled {
                guard let nap = self?.startPause(pause) else { return }
                await nap.value
                guard let self, !Task.isCancelled else { return }
                // a request of the user found out first
                if !self.changed { await self.recheck() }
                pause = Self.nextPause(pause, changed: self.changed, first: checkEvery, limit: checkLimit)
                self.changed = false
            }
        }
    }

    private func startPause(_ pause: Duration) -> Task<Void, Never> {
        let nap = Task { _ = try? await Task.sleep(for: pause) }
        pausing = nap
        return nap
    }

    private func stopWatching() {
        watching?.cancel()
        watching = nil
        pausing?.cancel()
    }

    private func reachChanged() {
        changed = true
        pausing?.cancel()
    }

    /// Nothing else is asking the PC just now. An answer, an upload or a read says by itself whether the PC is there (and a
    /// PC busy with an answer must not look lost), and waiting questions have their own check (waitForPC).
    private var mayRecheck: Bool {
        active && !gone && !checking && !busy && answering == nil && queueSending == nil && upload?.isSending != true && !transcribing
            && (hello != nil || !waiting.contains { !$0.failed })
    }

    /// No "Connecting…" and no notice; a PC that is back is read again
    private func recheck() async {
        guard mayRecheck else { return }
        let answer: Result<Hello, Error>
        do { answer = .success(try await limited(helloLimit) { [service] in try await service.hello() }) } catch { answer = .failure(error) }
        // something newer asks the PC, or the app was left
        guard !Task.isCancelled, mayRecheck else { return }
        switch answer {
        case .success(let h):
            let back = h.signedIn && (hello == nil || !workspacesRead)
            hello = h
            silent = false
            // a task of its own: leaving the app ends the checks, not a read that is on its way
            if back { await Task { await refresh() }.value } else if clock.now - reportsRead >= reportsEvery { syncReports() }
        case .failure(let error):
            let problem = (error as? APIError)?.problem ?? .unreachable
            if problem.removesPairing { failed(error) } else { noAnswer(problem) }
        }
    }

    /// The open chat takes over the report marks from the PC: when the app is open again, and then at most once a minute,
    /// because the whole chat is read for them, perhaps over mobile data. In a task of its own: the checks do not wait for it.
    private func syncReports() {
        guard let shownChat, offersReports else { return }
        reportsRead = clock.now
        Task { await shownChat.syncReports() }
    }

    /// the workspaces whose chats Recent was read from
    private var recentRead: Set<Int> = []

    /// The workspaces whose chats Recent reads, at most 8: the chosen one always, then the newest others. The PC lists
    /// workspaces oldest first, so taking the first 8 left out the chats of every newer one (#672; Android #673).
    nonisolated static func recentSources(_ workspaces: [Workspace], chosen: Int?) -> [Workspace] {
        let mine = workspaces.filter { $0.id == chosen }
        let others = workspaces.filter { $0.id != chosen }.sorted { $0.id > $1.id }
        return Array((mine + others).prefix(8))
    }

    /// the newest chats of the workspaces of `recentSources`
    func loadRecent() async {
        silent = false      // read after the PC answered something
        guard workspacesRead, let workspaces else { return }
        let service = self.service
        let sources = Self.recentSources(workspaces, chosen: workspace?.id)
        let found = await withTaskGroup(of: [RecentChat].self) { group in
            for ws in sources {
                group.addTask { ((try? await service.chats(workspaceID: ws.id)) ?? []).map { RecentChat(workspace: ws, chat: $0) } }
            }
            var all: [RecentChat] = []
            for await list in group { all += list }
            return all
        }
        recentRead = Set(sources.map(\.id))
        recent = Array(found.sorted { $0.chat.createdAt > $1.chat.createdAt }.prefix(8))
    }

    /// a workspace was chosen: if Recent did not read its chats yet, it reads them now
    func chosenWorkspaceChanged() async {
        guard let id = workspace?.id, workspacesRead, !recentRead.contains(id) else { return }
        await loadRecent()
    }

    func loadChats(_ workspace: Workspace) async {
        await request(again: { [weak self] in await self?.loadChats(workspace) }) { chats[workspace.id] = try await service.chats(workspaceID: workspace.id) }
    }

    func delete(_ chat: ChatSummary, in workspace: Workspace) async {
        await request {
            try await service.deleteChat(chatID: chat.id)
            chats[workspace.id]?.removeAll { $0.id == chat.id }
            recent.removeAll { $0.chat.id == chat.id }
        }
    }

    // MARK: questions that wait for the PC

    private func readWaiting() { waiting = queue?.forPC(pc.id) ?? [] }

    /// The id of the question that waits now. nil: there is no queue, or it is full (the question then stays in the field)
    func keep(_ request: ChatRequest, in workspace: Workspace, newChat: String? = nil) -> String? {
        let q = QueuedQuestion(pcID: pc.id, workspaceID: workspace.id, workspaceName: workspace.name, chatID: request.chatID, newChat: newChat,
                               text: request.message, model: request.model, useKnowledgeBase: request.useKnowledgeBase,
                               useWebSearch: request.useWebSearch, freshDocumentIDs: request.freshDocumentIDs, language: request.language)
        guard !gone, queue?.add(q) == true else { return nil }
        readWaiting()
        hello = nil
        refusal = nil
        notice = nil
        info = String(localized: "queue_saved_ios")
        waitForPC()
        return q.id
    }

    /// why a question for a PC that cannot be reached was not kept
    var whyNotKept: String? {
        guard !gone, let queue else { return nil }
        return queue.isFull ? L.format("queue_full_ios", QuestionQueue.max) : String(localized: "queue_not_kept_ios")
    }

    /// a question asked in a new chat made it a chat on the PC: what still waits from there goes into it
    func join(_ newChat: String, to chatID: Int) {
        queue?.join(newChat, to: chatID)
        readWaiting()
    }

    func cancelWaiting(_ id: String) {
        if queueSending == id { return }      // on its way already: the answer comes as usual
        queue?.remove(id)
        readWaiting()
    }

    /// "Send again" on a failed question, by the user's hand only: it is sent once, as soon as the PC can be reached
    func sendAgain(_ id: String) {
        queue?.sendAgain(id)
        readWaiting()
        waitForPC()
        Task { await tryWaiting() }
    }

    /// The app is open or left. Nothing is sent while it is left; open again, the PC is asked at once.
    func setActive(_ now: Bool) {
        guard now != active else { return }
        active = now
        networkWatch?.appActive(now)
        guard now else { return stopWatching() }
        watchConnection()
        queue?.recoverInterrupted(except: queueSending)
        readWaiting()
        waitForPC()
        showKept()      // the device was locked when the app started
        dayChanged()    // it may be another day
        if waiting.contains(where: { !$0.failed }), hello == nil { Task { await tryWaiting() } } else { Task { await checkConnection(); await sendWaiting() } }
    }

    /// While questions wait and the app is open: asks the PC every half minute whether it can be reached again (only the
    /// small hello, to the paired PC); then everything is read again and the questions are sent.
    private func waitForPC() {
        guard retry == nil, !gone, waiting.contains(where: { !$0.failed }) else { return }
        let every = retryEvery
        retry = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(for: every)
                guard let self, !Task.isCancelled, self.waiting.contains(where: { !$0.failed }) else { break }
                await self.tryWaiting()
            }
            self?.retry = nil
        }
    }

    private func tryWaiting() async {
        guard active, !gone else { return }
        if hello?.signedIn == true {
            await sendWaiting()
            // the PC was still starting when its workspaces were asked for
            if !workspacesRead, waiting.isEmpty, hello != nil, !gone { await refresh() }
            return
        }
        // nobody is signed in on the PC yet: asked again quietly, without its notice every half minute
        do {
            let now = try await service.hello()
            refusal = nil
            guard now.signedIn, !gone else { return }
        } catch {
            // the line under the PC's name: it is back and refuses for now (StarkLLM is still starting), or it is gone
            if !gone { refusal = (error as? APIError).flatMap { $0.problem.refusesForNow ? $0.problem : nil } }
            return
        }
        await refresh()
    }

    /// Sends the waiting questions of this PC, one after the other; stops when the PC cannot be reached again
    func sendWaiting() async {
        guard let queue, queueSending == nil else { return }
        for first in queue.forPC(pc.id) where !first.failed {
            // one answer at a time: the PC's model is busy while another answer is coming in (the next round goes on)
            guard active, !gone, answering == nil, queueSending == nil else { break }
            // cancelled meanwhile (the list is the one from the start)
            // and read again: the question before it may have made the new chat of both a chat on the PC
            guard let q = queue.forPC(pc.id).first(where: { $0.id == first.id && !$0.failed }) else { continue }
            // a new question in a chat would stop the answer the PC is still writing there
            if let chat = q.chatID, let s = try? await service.session(chatID: chat), s.generating { break }
            guard active, !gone, answering == nil, queueSending == nil else { break }
            // written down first: if the app ends while it is being sent, it is not sent a second time
            guard queue.setSending(q.id, true) else { break }
            queueSending = q.id
            let reached = ChatIDBox()
            var goOn = true
            do {
                let request = ChatRequest(workspaceID: q.workspaceID, chatID: q.chatID, message: q.text, language: q.language,
                                          model: q.model, useKnowledgeBase: q.useKnowledgeBase,
                                          useWebSearch: q.useWebSearch == true && offersWebSearch, requestID: UUID().uuidString,
                                          freshDocumentIDs: q.freshDocumentIDs)
                let id = try await service.ask(request, onChat: { id in
                    reached.set(id)
                    if id > 0, let newChat = q.newChat { queue.join(newChat, to: id) }
                }, onText: { _ in })
                await arrived(q, chatID: id, complete: true)
            } catch {
                let problem = error as? APIError
                if let id = reached.value, id > 0 {
                    await arrived(q, chatID: id, complete: false)      // the PC has the question and goes on writing
                } else if let problem, problem.staysWaiting {
                    _ = queue.setSending(q.id, false)
                    hello = nil
                    refusal = problem.problem.refusesForNow ? problem.problem : nil
                    goOn = false
                } else {
                    // a broken connection or a broken-off answer: the PC may have it
                    queue.markFailed(q.id, interrupted: problem == nil || problem?.sent == true)
                    if problem?.problem.removesPairing == true { failed(error); goOn = false }
                }
            }
            queueSending = nil
            if gone { return }
            readWaiting()
            if !goOn { break }
        }
        waitForPC()
    }

    private func arrived(_ q: QueuedQuestion, chatID: Int, complete: Bool) async {
        guard !gone else { return }
        queue?.remove(q.id)
        let ws = workspaces?.first { $0.id == q.workspaceID } ?? Workspace(id: q.workspaceID, name: q.workspaceName)
        // a stream that ended is not yet a whole answer: the PC says what it saved
        let ending = complete ? (try? await service.session(chatID: chatID))?.ending ?? .whole : .writing
        guard !gone else { return }
        answered.append(Answered(id: q.id, workspace: ws, chatID: chatID, question: q.text, ending: ending))
        if ending == .writing || ending == .failed { Task { await followUp(q.id, chatID: chatID) } }
        shownChat?.asked(q.id, in: chatID)
        if let shownChat, shownChat.chatID == chatID { await shownChat.reload() }
        await loadRecent()
    }

    /// The PC goes on writing the answer to a waiting question: Home says so until it is done. An answer that is not
    /// there (yet) is asked for twice: after a broken connection the PC needs a moment to save what it has.
    private func followUp(_ id: String, chatID: Int) async {
        var waited = Duration.zero
        var missing = false
        while waited < pollLimit, !gone, answered.contains(where: { $0.id == id }) {
            if active, let s = try? await service.session(chatID: chatID), s.ending != .writing {
                if s.ending != .failed || missing {
                    // an older PC saves what there was and does not say whether that is all
                    let ending = s.ending == .whole && !s.finishesAnswers ? .failed : s.ending
                    if let i = answered.firstIndex(where: { $0.id == id }) { answered[i].ending = ending }
                    return
                }
                missing = true
            }
            try? await Task.sleep(for: pollEvery)
            if active { waited += pollEvery }
        }
    }

    /// the chat's id as soon as the PC answered
    private final class ChatIDBox: @unchecked Sendable {
        private let lock = NSLock()
        private var id: Int?
        func set(_ v: Int) { lock.withLock { id = v } }
        var value: Int? { lock.withLock { id } }
    }

    // MARK: this PC

    func refreshPC() async {
        await request(again: { [weak self] in await self?.refreshPC() }) {
            do {
                let s = try await service.pcStatus()
                status = s
                hello?.level = s.level
                if s.offline { pcOffline = true }
            } catch let error as APIError where error.problem == .server {
                // a PC with the first phone link has no status page: the screen shows what it knows
            }
            if let e = try await optional(service.engineStatus) { engine = e }
        }
    }

    /// an action on the PC, after the device confirmed the person
    func runAction(_ name: String, check: PersonCheck) async {
        guard canManage, actionRunning == nil, ["backup-now", "go-offline"].contains(name) else { return }
        guard check.available else {
            notice = String(localized: "app_lock_unavailable_ios")
            return
        }
        actionRunning = name
        defer { actionRunning = nil }
        guard await check.confirm(String(localized: name == "go-offline" ? "action_offline" : "action_backup")) else { return }
        notice = nil
        info = nil
        do {
            let ok = try await service.action(name)
            if name == "go-offline" {
                // the PC answers before it switches: only that it accepted is known here
                if ok { info = String(localized: "action_offline_accepted_ios") } else { notice = String(localized: "action_offline_failed_ios") }
            } else if ok {
                info = String(localized: "action_backup_done")
            } else {
                notice = String(localized: "action_backup_failed")
            }
            if name == "backup-now", let s = try? await service.pcStatus() { status = s }
        } catch {
            failed(error)
        }
    }

    // MARK: deadlines

    func loadDeadlines() async {
        var read = false
        await request(again: { [weak self] in await self?.loadDeadlines() }) {
            deadlines = counted(try await service.deadlines().deadlines)
            read = true
            onRead?()
        }
        if !read, !Task.isCancelled { deadlinesOld() }
    }

    /// the deadline moves only after the PC agreed
    func setDone(_ d: Deadline, _ done: Bool) async {
        await request {
            do {
                try await service.setDeadlineDone(key: d.key, done: done)
            } catch {
                if let now = try? await service.deadlines() { deadlines = counted(now.deadlines) }     // the PC is the authority
                throw error
            }
            if let i = deadlines?.firstIndex(where: { $0.key == d.key }) { deadlines?[i].done = done }
            onRead?()
        }
    }

    /// after a new document was read; without a notice when it does not work
    func refreshDeadlines() async {
        if let h = try? await service.home() { home = h }
        if let n = try? await service.inboxCount() { inboxCount = n }
        if let d = try? await service.deadlines() {
            deadlines = counted(d.deadlines)
            onRead?()
        } else { deadlinesOld() }
    }

    // MARK: sending documents and photos

    /// `chat`: the one it was attached in; its next question names the document
    func send(_ file: UploadFile, to workspace: Workspace, for chat: ChatModel? = nil) {
        guard upload?.isSending != true else {
            file.delete()
            return
        }
        upload?.cancel()      // the one before was sent; the PC goes on reading it
        let next = UploadModel(name: file.name, workspace: workspace, chat: chat)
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
    nonisolated static var language: String? { L.language }
}

/// `work`, given up after `limit`: the PC is then silent
private func limited<T: Sendable>(_ limit: Duration, _ work: @escaping @Sendable () async throws -> T) async throws -> T {
    try await withThrowingTaskGroup(of: T.self) { group in
        group.addTask { try await work() }
        group.addTask {
            try await Task.sleep(for: limit)
            throw APIError(.noAnswer)
        }
        defer { group.cancelAll() }
        guard let first = try await group.next() else { throw APIError(.noAnswer) }
        return first
    }
}
