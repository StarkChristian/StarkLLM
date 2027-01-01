import Foundation
import StarkCore
import StarkLink
import Testing
@testable import StarkLLM

/// Asking and reading chats against a stand-in for the PC
@MainActor
struct ChatTests {
    let letters = Workspace(id: 1, name: "Letters")

    /// a PC up to 2.8.3 drops the web search of a phone without a word: the switch is hidden and the question does not ask for it
    @Test(arguments: [[], ["web_search"]]) func theWebIsSearchedOnlyThroughAPCThatOffersIt(features: [String]) async throws {
        let service = FakeChat()
        service.features = features
        let pc = model(service)
        await pc.refresh()
        pc.useWebSearch = true      // turned on earlier, with another version of the PC
        #expect(pc.offersWebSearch == !features.isEmpty)
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        #expect(chat.send())
        await until { !chat.isAnswering && !chat.settling }
        #expect(service.asked.first?.useWebSearch == !features.isEmpty)
    }

    @Test func aQuestionGetsItsStreamedAnswerAndThenItsSources() async throws {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        #expect(pc.workspace == letters && pc.hello?.pcName == "PC" && pc.models == ["m1"])
        pc.model = "m1"
        pc.useKnowledgeBase = true
        let chat = pc.newChat(in: letters)
        chat.input = "  How much?  "
        #expect(chat.send())
        #expect(chat.input.isEmpty && chat.isAnswering)
        #expect(chat.lines.map(\.text) == ["How much?", ""])
        await until { !chat.isAnswering && !chat.settling }
        #expect(chat.chatID == 42 && chat.title == "Bill")
        #expect(chat.lines.last == ChatLine(role: "assistant", text: "52 euros", sources: FakeChat.sources))
        let sent = try #require(service.asked.first)
        #expect(sent.workspaceID == 1 && sent.chatID == nil && sent.message == "How much?" && sent.stream)
        #expect(sent.model == "m1" && sent.useKnowledgeBase && sent.language == PCModel.language)
        #expect(pc.recent.map(\.chat.title) == ["Bill"])

        // the next question belongs to the same chat
        chat.input = "And by when?"
        chat.send()
        await until { !chat.isAnswering && !chat.settling }
        #expect(service.asked.last?.chatID == 42)
    }

    @Test func theLanguageIsACodeThePcKnows() {
        let language = PCModel.language ?? ""
        #expect(language.count == 2 && language == language.lowercased())
    }

    @Test func aBusyPcKeepsWhatIsShownAndIsAskedAgainByTheUser() async throws {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        #expect(pc.connectionText == String(localized: "connected"))
        service.silent = ["home"]
        await pc.refresh()
        #expect(pc.notice == String(localized: "error_no_answer") && pc.silent && pc.hello != nil)
        #expect(pc.connectionText == String(localized: "connection_busy"), "not: not connected")
        #expect(pc.home != nil && pc.workspaces?.count == 2 && pc.inboxCount == 3 && pc.deadlines?.count == 1, "what was there stays")
        #expect(service.calls.suffix(3) == ["hello", "workspaces", "home"], "a PC that is silent is not asked for the next")
        let again = try #require(pc.tryAgain)
        service.silent = []
        await again()
        #expect(pc.notice == nil && pc.tryAgain == nil && !pc.silent && pc.connectionText == String(localized: "connected"))

        service.silent = ["hello"]
        await pc.refresh()
        #expect(pc.silent && pc.hello != nil && pc.tryAgain != nil)
        pc.notice = nil
        #expect(pc.tryAgain == nil, "the card is closed")
    }

    @Test func aBusyPcAtTheFirstStartIsNotCalledAway() async {
        let service = FakeChat(), pc = model(service)
        service.silent = ["hello"]
        await pc.refresh()
        #expect(pc.connectionText == String(localized: "connection_busy") && pc.notice == String(localized: "error_no_answer"))
    }

    @Test func aChangeThePcMayHaveMadeIsNotOfferedAgain() async throws {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        service.silent = ["done"]
        await pc.setDone(try #require(pc.deadlines?.first), true)
        #expect(pc.notice == String(localized: "error_no_answer") && pc.tryAgain == nil && pc.deadlines?.first?.done == false)
    }

    @Test func aChatThatDidNotComeIsReadAgain() async throws {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        service.silent = ["session"]
        let chat = pc.open(ChatSummary(id: 42, title: "Bill"), in: Workspace(id: 1, name: "Letters"))
        await chat.appear()
        #expect(chat.lines.isEmpty)
        let again = try #require(pc.tryAgain)
        service.silent = []
        await again()
        #expect(chat.lines.count == 2 && pc.notice == nil)
    }

    @Test func otherProblemsHaveNoTryAgain() async {
        let service = FakeChat(), pc = model(service)
        service.helloFails = .unreachable
        await pc.refresh()
        #expect(pc.tryAgain == nil && !pc.silent && pc.connectionText == String(localized: "not_connected"))
    }

    @Test func oneAnswerAtATime() async {
        let service = FakeChat()
        service.mode = .hang
        let pc = model(service)
        let first = pc.newChat(in: letters)
        first.input = "one"
        first.send()
        let second = pc.newChat(in: letters)
        second.input = "two"
        #expect(!second.send())
        #expect(second.input == "two" && pc.notice == String(localized: "answer_running"))
        await until { first.chatID == 42 }
        // the chat whose answer comes in is shown as it stands when it is opened again
        #expect(pc.open(ChatSummary(id: 42, title: "Bill"), in: letters) === first)
        service.sessions = [FakeChat.chat("52", "stopped")]
        first.stop()
        await until { pc.answering == nil && first.lines.last?.stopped == true }
        #expect(first.lines.last == ChatLine(role: "assistant", text: "52", stopped: true))
        #expect(service.stops == service.asked.map(\.requestID))
        #expect(service.asked.count == 1)
    }

    @Test func aQuestionThePcNeverGotComesBackIntoTheField() async {
        let service = FakeChat()
        service.mode = .unreachable
        let pc = model(service)
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && !chat.settling }
        #expect(chat.lines.isEmpty && chat.input == "How much?")
        #expect(pc.notice == String(localized: "error_unreachable_ios"))
    }

    @Test func aCutOffAnswerIsReadFromThePcLater() async {
        let service = FakeChat()
        service.mode = .cutOff
        service.sessionFails = true
        let pc = model(service)
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && !chat.settling }
        await until { chat.lines.last == ChatLine(role: "assistant", text: "52", failed: true) }
        #expect(pc.notice == String(localized: "error_unreachable_ios"))
        service.sessionFails = false
        await chat.recover()
        #expect(chat.lines.last?.text == "52 euros" && chat.lines.last?.failed == false && pc.notice == nil)
    }

    /// the network comes back while the chat stays open: nobody has to leave the app or the chat first
    @Test func aCutOffAnswerOnTheScreenIsReadWhenThePcIsBack() async {
        let service = FakeChat()
        service.mode = .cutOff
        service.sessionFails = true
        let pc = model(service)
        let chat = pc.newChat(in: letters)
        pc.shownChat = chat
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && !chat.settling && chat.lines.last?.failed == true }
        #expect(pc.hello == nil)
        service.sessionFails = false
        await pc.checkConnection()
        await until { chat.lines.last?.text == "52 euros" && chat.lines.last?.failed == false }
        #expect(service.asked.count == 1, "the question is not sent again")
    }

    @Test func onlyNotPairedRemovesThePairing() async {
        for (problem, gone) in [(Problem.unpaired, true), (.wrongPC, false), (.unreachable, false), (.server, false)] {
            let service = FakeChat()
            service.helloFails = problem
            var unpaired = false
            let pc = model(service) { unpaired = true }
            await pc.refresh()
            #expect(unpaired == gone, "\(problem)")
            #expect(pc.notice != nil)
        }
    }

    @Test func deletingAChatNeedsThePcsYes() async {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        await pc.loadChats(letters)
        let chat = pc.chats[1]![0]
        service.deleteFails = true
        await pc.delete(chat, in: letters)
        #expect(pc.chats[1]?.count == 1 && pc.notice == String(localized: "error_not_allowed_ios"))
        service.deleteFails = false
        await pc.delete(chat, in: letters)
        #expect(pc.chats[1]?.isEmpty == true && pc.recent.isEmpty)
    }

    @Test func unpairingForgetsTheChoices() throws {
        let prefs = try #require(UserDefaults(suiteName: UUID().uuidString))
        let pc = PCModel(pc: Self.paired, service: FakeChat(), prefs: prefs)
        pc.model = "m1"
        pc.workspaceID = 2
        #expect(PCModel(pc: Self.paired, service: FakeChat(), prefs: prefs).workspaceID == 2)
        pc.forgetChoices()
        let again = PCModel(pc: Self.paired, service: FakeChat(), prefs: prefs)
        #expect(again.model == nil && again.workspaceID == 0)
    }

    private static let paired = PairedPC(pcName: "PC", addresses: ["192.168.0.2"], port: 1, fingerprint: "f", deviceID: "d")

    private func model(_ service: FakeChat, onUnpaired: @escaping () -> Void = {}) -> PCModel {
        PCModel(pc: Self.paired, service: service, prefs: UserDefaults(suiteName: UUID().uuidString)!, onUnpaired: onUnpaired)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }
}

class FakeChat: ChatService, @unchecked Sendable {
    enum Mode { case answer, hang, hangBefore, unreachable, cutOff, sentThenLost }
    /// a chat whose one answer stands like this
    static func chat(_ text: String?, _ status: String, finishes: Bool = true) -> ChatSession {
        ChatSession(chatID: 42, title: "Bill", messages: [SessionMessage(role: "user", content: "How much?")]
            + (text.map { [SessionMessage(role: "assistant", content: $0, status: status)] } ?? []),
            generating: status == "generating", answerStatus: status, finishesAnswers: finishes)
    }

    static let sources = AnswerSources(documents: ["bill.pdf"], unverifiedQuotes: [])

    private let lock = NSLock()
    private var _asked: [ChatRequest] = []
    private var _done: [String] = []
    private var _uploaded: [String] = []
    private var _statusCalls = 0
    private var _stops: [String] = []
    var stops: [String] { lock.withLock { _stops } }
    var stopFails = false
    var sessionFails = false
    /// the PC has read the chat and its answer is still on the way
    var sessionWaits = false
    private(set) var sessionWaiting = false
    /// what the PC says about the chat, one after the other; the last one stays
    var sessions: [ChatSession] = []
    private var _transcribed: [String] = []
    var transcribed: [String] { lock.withLock { _transcribed } }
    var transcript = "how much"
    private var _actions: [String] = []
    var actions: [String] { lock.withLock { _actions } }
    var actionOK = true
    var level = "work"
    var statusFails: Problem?
    var homeFails = false
    /// the deadlines cannot be read
    var deadlinesFail: Problem?
    var messages: [SessionMessage]?
    /// what an answer streams in
    var pieces: [String]?
    var deadlineList = #"{"deadlines":[{"key":"a","date":"2026-12-15","state":"soon","days":3}]}"#
    /// the PC takes the request and says nothing
    var silent: Set<String> = []
    private var _calls: [String] = []
    var calls: [String] { lock.withLock { _calls } }
    private func call(_ name: String) throws {
        lock.withLock { _calls.append(name) }
        if silent.contains(name) { throw APIError(.noAnswer) }
    }
    var statuses: [String] = []
    var uploadFails: Problem?
    var uploadReason: String?
    var reindexHelps = false
    var uploadHangs = false
    var fileLost = false
    var uploaded: [String] { lock.withLock { _uploaded } }
    var statusCalls: Int { lock.withLock { _statusCalls } }
    var done: [String] { lock.withLock { _done } }
    var mode = Mode.answer
    var helloFails: Problem?
    /// takes the connection and says nothing, as a PC that went to sleep
    var helloHangs = false
    var signedIn = true
    var features: [String] = []
    var askFails: Problem?
    var deleteFails = false

    var asked: [ChatRequest] { lock.withLock { _asked } }

    func hello() async throws -> Hello {
        try call("hello")
        if helloHangs { try await Task.sleep(for: .seconds(60)) }
        if let helloFails { throw APIError(helloFails) }
        return Hello(pcName: "PC", version: "2.7.0", signedIn: signedIn, level: level, via: "home", features: features)
    }
    func workspaces() async throws -> [Workspace] {
        try call("workspaces")
        return workspaceList ?? [Workspace(id: 1, name: "Letters"), Workspace(id: 2, name: "Books")]
    }
    /// other workspaces and their chats (RecentTests)
    var workspaceList: [Workspace]?
    var chatsOf: [Int: [ChatSummary]]?
    private var _chatsAsked: [Int] = []
    var chatsAsked: [Int] { lock.withLock { _chatsAsked } }
    func models() async throws -> [String] { ["m1"] }
    func chats(workspaceID: Int) async throws -> [ChatSummary] {
        lock.withLock { _chatsAsked.append(workspaceID) }
        if let chatsOf { return chatsOf[workspaceID] ?? [] }
        return workspaceID == 1 ? [ChatSummary(id: 42, title: "Bill")] : []
    }
    func stopAnswer(requestID: String) async throws {
        lock.withLock { _stops.append(requestID) }
        if stopFails { throw APIError(.server) }
    }
    func session(chatID: Int) async throws -> ChatSession {
        try call("session")
        if sessionFails { throw APIError(.unreachable) }
        if let next = lock.withLock({ sessions.count > 1 ? sessions.removeFirst() : sessions.first }) { return next }
        let messages = self.messages
        if sessionWaits { sessionWaiting = true }
        while sessionWaits { try await Task.sleep(for: .milliseconds(5)) }
        if let messages { return ChatSession(chatID: chatID, title: "Bill", messages: messages) }
        return ChatSession(chatID: chatID, title: "Bill", messages: [
            SessionMessage(role: "user", content: "How much?"),
            SessionMessage(role: "assistant", content: "52 euros", sources: Self.sources),
        ])
    }
    func deadlines() async throws -> Deadlines {
        if let deadlinesFail { throw APIError(deadlinesFail) }
        return try JSONDecoder().decode(Deadlines.self, from: Data(deadlineList.utf8))
    }
    func deadlinesAhead() async throws -> DeadlinesAhead? { nil }
    func upload(workspaceID: Int, file: URL, fileName: String, mimeType: String,
                onProgress: @escaping @Sendable (Double) -> Void) async throws -> UploadResult {
        lock.withLock { _uploaded.append("\(workspaceID) \(fileName) \(mimeType)") }
        if fileLost { throw LinkError.fileUnreadable }
        if let uploadFails { throw APIError(uploadFails, reason: uploadReason) }
        onProgress(0.5)
        if uploadHangs { try await Task.sleep(for: .seconds(60)) }
        return UploadResult(id: 7, status: "uploading")
    }
    func documentStatus(workspaceID: Int, documentID: Int) async throws -> UploadResult {
        lock.withLock {
            _statusCalls += 1
            return UploadResult(id: documentID, status: statuses.isEmpty ? "indexed" : statuses.removeFirst(),
                                reason: uploadReason, reindexHelps: reindexHelps)
        }
    }
    func transcribe(audio: Data, fileName: String, mimeType: String, uiLanguage: String?, phoneLanguages: String) async throws -> Transcription {
        if let askFails { throw APIError(askFails) }
        lock.withLock { _transcribed.append("\(fileName) \(mimeType) \(uiLanguage ?? "") \(phoneLanguages) \(audio.count)") }
        return heard ?? Transcription(text: transcript)
    }
    /// what `transcribe` answers instead of `transcript`
    var heard: Transcription?
    var again: Result<Transcription, APIError> = .success(Transcription(text: "wie viel", language: "de", id: "r1"))
    private var _dictationCalls: [String] = []
    var dictationCalls: [String] { lock.withLock { _dictationCalls } }
    func transcribeAgain(id: String, language: String) async throws -> Transcription {
        lock.withLock { _dictationCalls.append("again \(id) \(language)") }
        return try again.get()
    }
    func dictationDone(id: String, kept: Bool) async throws {
        lock.withLock { _dictationCalls.append("done \(id) \(kept)") }
    }
    func home() async throws -> Home {
        try call("home")
        if homeFails { throw APIError(.server) }
        return try JSONDecoder().decode(Home.self, from: Data(#"{"recent":[{"id":1,"filename":"r.pdf","sender":"Debt Ltd","asked_amount":"148.90 GBP","suspicious":true},{"id":2,"filename":"e.png","sender":"Eaux","ai_note":true},{"id":3,"filename":"c.pdf"}]}"#.utf8))
    }
    func inboxCount() async throws -> Int {
        try call("inbox")
        if homeFails { throw APIError(.server) }
        return 3
    }
    func pcStatus() async throws -> PCStatus {
        if let statusFails { throw APIError(statusFails) }
        return try JSONDecoder().decode(PCStatus.self, from: Data(#"{"version":"2.7.0","level":"\#(level)"}"#.utf8))
    }
    func engineStatus() async throws -> EngineStatus {
        try JSONDecoder().decode(EngineStatus.self, from: Data(#"{"text_model":{"name":"qwen3:8b","status":"online"}}"#.utf8))
    }
    func action(_ name: String) async throws -> Bool {
        lock.withLock { _actions.append(name) }
        return actionOK
    }
    func setDeadlineDone(key: String, done: Bool) async throws {
        if silent.contains("done") { throw APIError(.noAnswer, sent: true) }
        if deleteFails { throw APIError(.notAllowed) }
        lock.withLock { _done.append("\(key) \(done)") }
    }
    func deleteChat(chatID: Int) async throws { if deleteFails { throw APIError(.notAllowed) } }
    private var _reports: [String] = []
    var reports: [String] { lock.withLock { _reports } }
    var reported: Result<Reported, APIError> = .success(.done)
    func reportAnswer(messageID: Int, report: AnswerReport?) async throws -> Reported {
        lock.withLock { _reports.append("\(messageID) " + (report.map { "\($0.reason) \($0.note ?? "")" } ?? "-")) }
        return try reported.get()
    }

    func ask(_ request: ChatRequest, onChat: @Sendable (Int) -> Void, onText: @Sendable (String) -> Void) async throws -> Int {
        lock.withLock { _asked.append(request) }
        if mode == .unreachable { throw APIError(.unreachable) }
        if mode == .sentThenLost { throw APIError(.unreachable, sent: true) }
        if let askFails { throw APIError(askFails) }
        if mode == .hangBefore { try await Task.sleep(for: .milliseconds(150)) }
        onChat(42)
        if let pieces { for p in pieces { onText(p) } } else { onText("52") }
        if mode == .hangBefore { try await Task.sleep(for: .seconds(60)) }
        if mode == .hang { try await Task.sleep(for: .seconds(60)) }
        if mode == .cutOff { throw APIError(.unreachable) }
        if pieces == nil { onText("52 euros") }
        return 42
    }
}
