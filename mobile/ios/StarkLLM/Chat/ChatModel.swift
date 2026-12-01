import Foundation
import Observation
import StarkCore
import UIKit

/// One chat: its questions and answers, and the answer that is coming in. It is the value of the navigation, so an
/// answer goes on (and is shown again) when the screen is left.
@MainActor @Observable
final class ChatModel {
    let workspace: Workspace
    private(set) var chatID: Int?
    private(set) var title: String
    private(set) var lines: [ChatLine] = []
    private(set) var loading = false
    /// its only question waits for the PC now: the screen of this new chat closes
    private(set) var closes = false
    /// the question field; a question the PC never got comes back into it
    var input = ""

    private let pc: PCModel
    private var work: Task<Int, Error>?

    init(pc: PCModel, workspace: Workspace, chatID: Int? = nil, title: String = "") {
        (self.pc, self.workspace, self.chatID, self.title) = (pc, workspace, chatID, title)
    }

    var isAnswering: Bool { pc.answering === self }

    /// reads the chat from the PC, unless it is shown already
    func load() async {
        guard let chatID, lines.isEmpty, !loading else { return }
        loading = true
        do {
            show(try await pc.service.session(chatID: chatID))
        } catch {
            pc.failed(error) { [weak self] in
                self?.pc.notice = nil
                await self?.load()
            }
        }
        loading = false
    }

    /// an answer to a waiting question of this chat is there
    func reload() async {
        guard let chatID, !isAnswering, let session = try? await pc.service.session(chatID: chatID), !isAnswering else { return }
        show(session)
    }

    private func show(_ session: ChatSession) {
        lines = session.lines
        if !session.title.isEmpty { title = session.title }
    }

    /// Sends what is in the field. False: not sent (empty, or another answer is coming in), and the field keeps it.
    @discardableResult
    func send() -> Bool {
        let question = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !question.isEmpty else { return false }
        guard pc.answering == nil, pc.queueSending == nil else {
            pc.notice = String(localized: "answer_running")
            return false
        }
        input = ""
        pc.notice = nil
        pc.answering = self
        lines.append(ChatLine(role: "user", text: question))
        lines.append(ChatLine(role: "assistant", text: "", streaming: true))
        let request = ChatRequest(workspaceID: workspace.id, chatID: chatID, message: question, language: PCModel.language,
                                  model: pc.model.flatMap { pc.models.contains($0) ? $0 : nil },
                                  useKnowledgeBase: pc.useKnowledgeBase)
        Task { await answer(request) }
        return true
    }

    func stop() { work?.cancel() }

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
        let background = UIApplication.shared.beginBackgroundTask(withName: "answer")
        defer {
            pc.answering = nil
            work = nil
            if background != .invalid { UIApplication.shared.endBackgroundTask(background) }
        }
        let (events, events_) = AsyncStream.makeStream(of: Progress.self, bufferingPolicy: .bufferingNewest(1))
        let box = ProgressBox()
        let service = pc.service
        let work = Task {
            defer { events_.finish() }
            return try await service.ask(request, onChat: { id in events_.yield(box.change { $0.chat = id }) },
                                         onText: { text in events_.yield(box.change { $0.text = text }) })
        }
        self.work = work
        // the PC answered at all: a failure after this is a cut-off answer, not a question it never got
        var reached = false
        for await event in events {
            reached = true
            if chatID == nil, let id = event.chat, id > 0 { chatID = id }
            if let text = event.text { changeLast { $0.text = text } }
            try? await Task.sleep(for: Self.showEvery)
        }
        do {
            let id = try await work.value
            // the source line and the quotation check are saved with the answer once it is complete
            if let session = try? await service.session(chatID: id), session.lines.last?.isQuestion == false {
                show(session)
            } else {
                changeLast { $0.streaming = false }
            }
            await pc.loadRecent()
        } catch {
            if error is CancellationError || work.isCancelled {
                changeLast { $0.streaming = false }       // "Stop": what came stays
                if lines.last?.text.isEmpty == true { lines.removeLast() }
                return
            }
            let problem = error as? APIError
            if !reached, problem?.keepsForLater == true, pc.keep(request, in: workspace) {
                // it waits on this device; the chat shows what it showed before it was asked
                lines.removeLast(2)
                closes = chatID == nil && lines.isEmpty
                return
            }
            pc.failed(error)
            if reached || problem?.sent == true {
                changeLast { $0.streaming = false; $0.failed = true }
            } else {
                lines.removeLast(2)
                if input.isEmpty { input = request.message }
                if problem?.keepsForLater == true, let why = pc.whyNotKept { pc.notice = why }
            }
        }
    }

    private func changeLast(_ change: (inout ChatLine) -> Void) {
        guard let i = lines.indices.last, !lines[i].isQuestion else { return }
        change(&lines[i])
    }

    /// The app is open again: an answer that was cut off meanwhile is read from the PC, which saved it.
    func recover() async {
        guard let chatID, !isAnswering, lines.last?.failed == true,
              let session = try? await pc.service.session(chatID: chatID), !isAnswering,
              session.lines.count >= lines.count, session.lines.last?.isQuestion == false else { return }
        pc.notice = nil
        show(session)
    }
}

extension ChatModel: Hashable {
    nonisolated static func == (a: ChatModel, b: ChatModel) -> Bool { a === b }
    nonisolated func hash(into hasher: inout Hasher) { hasher.combine(ObjectIdentifier(self)) }
}
