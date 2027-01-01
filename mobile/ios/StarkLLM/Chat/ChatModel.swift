import Foundation
import Observation
import StarkCore
import StarkLink
import SwiftUI

/// One chat: its questions and answers, and the answer that is coming in. It is the value of the navigation, so an
/// answer goes on (and is shown again) when the screen is left.
@MainActor @Observable
final class ChatModel {
    let workspace: Workspace
    private(set) var chatID: Int?
    private(set) var title: String
    private(set) var lines: [ChatLine] = []
    private(set) var loading = false
    /// the questions of this new chat that wait for the PC: it stays open and shows them (as on Android, #572)
    private(set) var kept: Set<String> = []
    /// what the waiting questions of this new chat have in common until the PC gives it a number
    private let newChat = UUID().uuidString
    /// the question field; a question the PC never got comes back into it
    var input = ""

    /// attached here since the last answer
    private(set) var fresh = FreshUploads()

    /// a document attached in this chat arrived on the PC
    func attached(_ document: Int, name: String = "") { fresh.add(document, name: name) }

    /// Stop was tapped and the PC has not confirmed it yet
    private(set) var stopping = false

    private let pc: PCModel
    private var work: Task<Int, Error>?
    private var reached = false
    private var polling: Task<Void, Never>?

    init(pc: PCModel, workspace: Workspace, chatID: Int? = nil, title: String = "") {
        (self.pc, self.workspace, self.chatID, self.title) = (pc, workspace, chatID, title)
    }

    var isAnswering: Bool { pc.answering === self }
    /// the stream has ended and the saved answer (title, sources) is being read from the PC
    private(set) var settling = false

    /// an answer of this chat comes in, over the connection or because the PC goes on writing it
    var isWriting: Bool { isAnswering || lines.last?.streaming == true }

    /// the id of the question this chat asked last
    private var requestID: String?
    /// the number of lines when the user stopped the last answer: the PC may have seen only a connection that ended
    private var stoppedAt: Int?

    /// an answer this app has not seen the end of
    private var unfinished: Bool { !isAnswering && (lines.last?.streaming == true || lines.last?.failed == true) }

    // MARK: reading

    /// The chat is on the screen (again): it is read from the PC, unless it is shown already and complete
    func appear() async {
        guard chatID != nil, !isAnswering, !loading, lines.isEmpty || unfinished else { return }
        loading = lines.isEmpty
        let result = await refetch()
        loading = false
        switch result {
        case .success(true): poll()
        case .failure(let error):
            pc.failed(error) { [weak self] in
                self?.pc.notice = nil
                await self?.appear()
            }
        default: break
        }
    }

    /// The chat is left: the PC goes on writing, the app asks again when the chat is opened
    func leave() {
        polling?.cancel()
        polling = nil
    }

    /// The app is open again: an answer that was not finished is read from the PC
    func recover() async {
        guard unfinished else { return }
        if case .success(let writing) = await refetch() {
            pc.notice = nil
            if writing { poll() }
        }
    }

    /// a question that waits and belongs to this chat
    func shows(_ q: QueuedQuestion) -> Bool {
        kept.contains(q.id) || chatID != nil && q.chatID == chatID && q.workspaceID == workspace.id
    }

    /// one of its questions waits
    var waits: Bool { pc.waiting.contains(where: shows) }

    /// the PC has a question that waited: the new chat it was asked in is that chat now
    func asked(_ question: String, in chat: Int) {
        guard kept.remove(question) != nil, chatID == nil, !isAnswering else { return }
        chatID = chat
    }

    /// an answer to a waiting question of this chat is there
    func reload() async {
        if case .success(true) = await refetch() { poll() }
    }

    /// reads the chat; whether the PC is still writing an answer of it
    private func refetch() async -> Result<Bool, Error> {
        guard let chatID else { return .success(false) }
        do {
            let session = try await pc.service.session(chatID: chatID)
            if isAnswering { return .success(false) }
            show(session)
            return .success(session.generating)
        } catch {
            return .failure(error)
        }
    }

    private func show(_ session: ChatSession) {
        let open = lines.last.flatMap { !$0.isQuestion && ($0.streaming || $0.failed) ? $0 : nil }
        // a chat that is behind what is shown (the question is not saved yet) does not replace it
        if open != nil, session.lines.count < lines.count - 1 { return }
        lines = session.lines
        if stoppedAt == lines.count, lines.last?.incomplete == true { changeLast { $0.stopped = true; $0.incomplete = false } }
        if !session.title.isEmpty { title = session.title }
        if session.generating { return }
        if let open, lines.last?.isQuestion == true {
            // the PC saved no answer: it failed before it wrote anything, or the PC was restarted
            if session.answerStatus != "stopped" { lines.append(ChatLine(role: "assistant", text: open.text, failed: true)) }
        } else if lines.last?.isQuestion == true, session.answerStatus == "error" {
            lines.append(ChatLine(role: "assistant", text: "", failed: true))
        } else if open != nil, !session.finishesAnswers {
            // an older PC saves what there was when the connection broke: it is not known whether that is all
            changeLast { $0.failed = true }
        }
    }

    /// Every two seconds while the PC is writing; given up after two minutes without a change (the line then says that
    /// the PC is still writing, and it is read again when the chat or the app is opened)
    private func poll() {
        guard polling == nil else { return }
        polling = Task { [weak self] in
            var last: String?
            var unchanged = Duration.zero
            while let self, !Task.isCancelled, unchanged < self.pc.pollLimit {
                try? await Task.sleep(for: self.pc.pollEvery)
                if Task.isCancelled { return }
                if case .success(false) = await self.refetch() { break }
                let text = self.lines.last?.text
                unchanged = text == last ? unchanged + self.pc.pollEvery : .zero
                last = text
            }
            if !Task.isCancelled { self?.polling = nil }
        }
    }

    // MARK: reporting

    /// Report stands under a whole answer the PC has saved, not under a question or an answer that is being written
    func offersReport(_ line: ChatLine) -> Bool {
        !line.isQuestion && !line.streaming && !line.text.isEmpty && line.id != nil && pc.offersReports
    }

    /// the question an answer belongs to: the last one before it
    func question(of line: ChatLine) -> String {
        guard let id = line.id, let i = lines.firstIndex(where: { $0.id == id }) else { return "" }
        return lines[..<i].last(where: \.isQuestion)?.text ?? ""
    }

    /// Marks an answer as reported on the PC, or takes that back (nil). Nil: the request failed and `pc.notice` says why.
    func report(_ line: ChatLine, _ report: AnswerReport?) async -> Reported? {
        guard let id = line.id else { return nil }
        pc.notice = nil
        do {
            let result = try await pc.service.reportAnswer(messageID: id, report: report)
            switch result {
            case .done:
                reportsMade += 1
                if let i = lines.firstIndex(where: { $0.id == id }) { lines[i].report = report }
                AccessibilityNotification.Announcement(String(localized: report == nil ? "report_taken_back" : "report_marked")).post()
            case .pcCannot:
                pc.notice = String(localized: "report_pc_too_old")
            case .gone:
                await reload()
                pc.info = String(localized: "report_gone")
            }
            return result
        } catch {
            pc.failed(error)
            return nil
        }
    }

    /// reports made or taken back here: a chat read from the PC before that does not undo it
    private var reportsMade = 0

    /// Reports made or taken back on the PC or on another device, while this chat stays open (the app window does the same,
    /// frontend/src/utils/reportSync.js). Only the marks are taken over, by the number of the message.
    func syncReports() async {
        guard let chatID, !isWriting, !loading, lines.contains(where: offersReport) else { return }
        let made = reportsMade
        guard let session = try? await pc.service.session(chatID: chatID), made == reportsMade else { return }
        for saved in session.lines {
            guard let id = saved.id, let i = lines.firstIndex(where: { $0.id == id }), lines[i].report != saved.report else { continue }
            lines[i].report = saved.report
        }
    }

    // MARK: asking

    /// Sends what is in the field. False: not sent (empty, or another answer is coming in), and the field keeps it.
    @discardableResult
    func send() -> Bool {
        let question = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !question.isEmpty else { return false }
        // a new question in a chat would stop the answer that is being written there
        guard pc.answering == nil, pc.queueSending == nil, !isWriting else {
            pc.notice = String(localized: "answer_running")
            return false
        }
        leave()
        input = ""
        pc.notice = nil
        pc.answering = self
        reached = false
        stopping = false
        lines.append(ChatLine(role: "user", text: question))
        lines.append(ChatLine(role: "assistant", text: "", streaming: true))
        let request = ChatRequest(workspaceID: workspace.id, chatID: chatID, message: question, language: PCModel.language,
                                  model: pc.model.flatMap { pc.models.contains($0) ? $0 : nil },
                                  useKnowledgeBase: pc.useKnowledgeBase, useWebSearch: pc.useWebSearch && pc.offersWebSearch, requestID: UUID().uuidString,
                                  freshDocumentIDs: fresh.toSend)
        requestID = request.requestID
        Task { await answer(request) }
        return true
    }

    /// Stop, for the answer this app asked for: the PC is told with the question's own id, so that it knows it was the
    /// user and not a connection that ended. Before it took the question there is nothing to stop there, so that waits
    /// for its first sign. A second tap closes the connection in any case.
    func stop() {
        if isAnswering {
            if stopping { work?.cancel(); return }
            stopping = true
            if reached { Task { await stopOnPC() } }
        }
    }

    /// the pairing ended: the connection is closed without another request
    func abandon() {
        leave()
        stopping = true
        work?.cancel()
    }

    private func stopOnPC() async {
        let work = self.work
        // a PC up to 2.8.3 does not know the call; there closing the connection stops the answer
        if let requestID { try? await pc.service.stopAnswer(requestID: requestID) }
        work?.cancel()
    }

    /// what came in so far; only the newest is shown
    private struct Progress: Sendable { var chat: Int?; var text: String? }

    private final class ProgressBox: @unchecked Sendable {
        private let lock = NSLock()
        private var now = Progress()
        func change(_ change: (inout Progress) -> Void) -> Progress { lock.withLock { change(&now); return now } }
    }

    /// a long answer is laid out again each time: not with every word
    static let showEvery = Duration.milliseconds(80)

    private func answer(_ request: ChatRequest) async {
        // iOS gives the app about 30 s after it is left; a longer answer is read from the PC when it comes back
        let background = BackgroundTime("answer")
        defer { background.end() }
        let (events, events_) = AsyncStream.makeStream(of: Progress.self, bufferingPolicy: .bufferingNewest(1))
        let box = ProgressBox()
        let service = pc.service
        let work = Task {
            defer { events_.finish() }
            return try await service.ask(request, onChat: { id in events_.yield(box.change { $0.chat = id }) },
                                         onText: { text in events_.yield(box.change { $0.text = text }) })
        }
        self.work = work
        for await event in events {
            if chatID == nil, let id = event.chat, id > 0 {
                chatID = id
                pc.join(newChat, to: id)
            }
            if let text = event.text { changeLast { $0.text = text } }
            // the PC has the question: a failure after this is a cut-off answer, not a question it never got
            if !reached {
                reached = true
                if stopping { Task { await stopOnPC() } }
            }
            try? await Task.sleep(for: Self.showEvery)
        }
        let result = await work.result
        let stopped = stopping || work.isCancelled
        self.work = nil
        settling = true
        pc.answering = nil
        defer { stopping = false; settling = false }
        switch result {
        case .success:
            // a question that fails keeps them for the next one
            fresh.answered(with: request.freshDocumentIDs)
            // the source line and the quotation check are saved with the answer once it is complete
            await finish(stopped: stopped, error: nil)
            await pc.loadRecent()
        case .failure(let error):
            let problem = error as? APIError
            if !reached, problem?.sent != true {
                lines.removeLast(2)
                if stopped { return }
                if problem?.keepsForLater == true, let id = pc.keep(request, in: workspace, newChat: chatID == nil ? newChat : nil) {
                    // it waits on this device; the chat shows what it showed before it was asked
                    if chatID == nil { kept.insert(id) }
                    return
                }
                pc.failed(error)
                if input.isEmpty { input = request.message }
                if problem?.keepsForLater == true, let why = pc.whyNotKept { pc.notice = why }
            } else {
                await finish(stopped: stopped, error: stopped ? nil : error)
            }
        }
    }

    /// The stream ended, by itself or not: the PC says how the answer stands. `error`: why it was cut off.
    private func finish(stopped: Bool, error: Error?) async {
        if stopped || error == nil { changeLast { $0.streaming = false } }
        stoppedAt = stopped ? lines.count : nil
        if error is CancellationError { return }
        guard let chatID else {
            changeLast { $0.streaming = false; $0.failed = !stopped }
            if let error { pc.failed(error) }
            return
        }
        guard let session = try? await pc.service.session(chatID: chatID) else {
            // not reachable: what came stays, and it is read when the app or the chat is opened again
            changeLast { $0.streaming = false; $0.failed = error != nil && !stopped; $0.stopped = stopped }
            if let error { pc.failed(error) }
            return
        }
        if isAnswering { return }
        // cut off, or complete: the saved answer (or the growing one). Stopped: the saved part, when there is one.
        if error != nil || session.lines.last?.isQuestion == false { show(session) }
        if stopped, !session.generating {
            if lines.last?.isQuestion == false, lines.last?.text.isEmpty == true, lines.last?.stopped == false { lines.removeLast() }
            else { changeLast { $0.stopped = true; $0.failed = false } }
        }
        if session.generating { poll() }
    }

    private func changeLast(_ change: (inout ChatLine) -> Void) {
        guard let i = lines.indices.last, !lines[i].isQuestion else { return }
        change(&lines[i])
    }
}

extension ChatModel: Hashable {
    nonisolated static func == (a: ChatModel, b: ChatModel) -> Bool { a === b }
    nonisolated func hash(into hasher: inout Hasher) { hasher.combine(ObjectIdentifier(self)) }
}
