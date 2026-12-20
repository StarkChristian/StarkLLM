import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Answers the PC goes on writing without this app (docs/phone-answer-api.md)
@MainActor
struct WritingTests {
    let letters = Workspace(id: 1, name: "Letters")

    @Test func aBrokenStreamIsFollowedUntilTheAnswerIsComplete() async {
        let service = FakeChat()
        service.mode = .cutOff
        service.sessions = [FakeChat.chat("52 e", "generating"), FakeChat.chat("52 eur", "generating"), FakeChat.chat("52 euros", "complete")]
        let pc = model(service), chat = ask(pc)
        await until { chat.lines.last?.text == "52 e" }
        #expect(chat.lines.last?.streaming == true && chat.isWriting && pc.answering == nil && pc.notice == nil)
        await until { chat.lines.last?.streaming == false }
        #expect(chat.lines.last == ChatLine(role: "assistant", text: "52 euros") && !chat.isWriting)
        #expect(service.asked.count == 1)
    }

    @Test func noNewQuestionWhileThePcIsWriting() async {
        let service = FakeChat()
        service.sessions = [FakeChat.chat("52", "generating")]
        let pc = model(service), chat = pc.open(ChatSummary(id: 42, title: "Bill"), in: letters)
        await chat.appear()
        chat.input = "And when?"
        #expect(!chat.send() && chat.input == "And when?" && service.asked.isEmpty)
    }

    /// an answer that was asked for elsewhere (the PC, another phone) is followed; it is not this app's to stop
    @Test func anOpenedChatShowsTheGrowingAnswer() async {
        let service = FakeChat()
        service.sessions = [FakeChat.chat("52", "generating")]
        let pc = model(service), chat = pc.open(ChatSummary(id: 42, title: "Bill"), in: letters)
        await chat.appear()
        #expect(chat.isWriting)
        chat.stop()
        #expect(service.stops.isEmpty && !chat.stopping)
        service.sessions = [FakeChat.chat("52 euros", "complete")]
        await until { !chat.isWriting }
        #expect(chat.lines.last == ChatLine(role: "assistant", text: "52 euros"))
    }

    @Test func pollingEndsWhenNothingChangesAndWhenTheChatIsLeft() async {
        let service = CountingChat()
        service.sessions = [FakeChat.chat("52", "generating")]
        let pc = model(service, limit: .milliseconds(60)), chat = pc.open(ChatSummary(id: 42, title: "Bill"), in: letters)
        await chat.appear()
        try? await Task.sleep(for: .milliseconds(400))
        let after = service.fetches
        try? await Task.sleep(for: .milliseconds(100))
        #expect(service.fetches == after && chat.lines.last?.streaming == true, "it says that the PC is still writing")

        let second = model(service, limit: .seconds(60)).open(ChatSummary(id: 42, title: "Bill"), in: letters)
        await second.appear()
        second.leave()
        try? await Task.sleep(for: .milliseconds(50))
        let left = service.fetches
        try? await Task.sleep(for: .milliseconds(100))
        #expect(service.fetches == left)
        service.sessions = [FakeChat.chat("52 euros", "complete")]
        await second.appear()
        #expect(second.lines.last == ChatLine(role: "assistant", text: "52 euros"))
    }

    @Test func anAnswerThatFailedBeforeItBegan() async {
        let service = FakeChat()
        service.mode = .cutOff
        service.sessions = [FakeChat.chat(nil, "error")]
        let pc = model(service), chat = ask(pc)
        await until { !chat.isWriting && chat.lines.last?.failed == true }
        #expect(chat.lines.map(\.text) == ["How much?", "52"])
        let opened = pc.open(ChatSummary(id: 42, title: "Bill"), in: letters)
        await opened.appear()
        #expect(opened.lines.last == ChatLine(role: "assistant", text: "", failed: true))
    }

    @Test func anOlderPcsPartIsNotShownAsComplete() async {
        let service = FakeChat()
        service.mode = .cutOff
        service.sessions = [FakeChat.chat("52 eu", "complete", finishes: false)]
        let chat = ask(model(service))
        await until { chat.lines.last?.text == "52 eu" }
        #expect(chat.lines.last?.failed == true)
    }

    @Test func stopBeforeThePcAnsweredWaitsForItsFirstSign() async {
        let service = FakeChat()
        service.mode = .hangBefore
        service.sessions = [FakeChat.chat("52", "stopped")]
        let pc = model(service), chat = ask(pc)
        chat.stop()
        #expect(chat.stopping && service.stops.isEmpty)
        await until { pc.answering == nil }
        #expect(service.stops.count == 1 && service.stops == service.asked.map(\.requestID))
        await until { chat.lines.last?.stopped == true && !chat.stopping }
    }

    @Test func stopAlsoWorksWithAnOlderPc() async {
        let service = FakeChat()
        service.mode = .hang
        service.stopFails = true
        service.sessions = [FakeChat.chat(nil, "complete", finishes: false)]
        let pc = model(service), chat = ask(pc)
        await until { chat.chatID == 42 }
        chat.stop()
        await until { pc.answering == nil && chat.lines.last?.stopped == true }
        #expect(chat.lines.last?.text == "52")
    }

    @Test func aStoppedQuestionThatNeverWentOutDoesNotWait() async {
        let service = FakeChat()
        service.mode = .unreachable
        let queue = QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), keys: MemoryQueueKey())
        let pc = model(service, queue: queue), chat = ask(pc)
        chat.stop()
        await until { pc.answering == nil }
        #expect(pc.waiting.isEmpty && chat.lines.isEmpty)
    }

    @Test func theQueueDoesNotStopAnAnswerInTheSameChat() async {
        let service = FakeChat()
        service.sessions = [FakeChat.chat("52", "generating")]
        let queue = QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), keys: MemoryQueueKey())
        _ = queue.add(QueuedQuestion(id: "a", pcID: "f", workspaceID: 1, chatID: 42, text: "And when?"))
        let pc = model(service, queue: queue)
        await pc.sendWaiting()
        #expect(service.asked.isEmpty && pc.waiting.count == 1)
        service.sessions = [FakeChat.chat("52 euros", "complete")]
        await pc.sendWaiting()
        #expect(service.asked.count == 1 && pc.waiting.isEmpty)
    }

    @Test func aWaitingQuestionWhoseAnswerIsStillWritten() async {
        let service = FakeChat()
        service.mode = .cutOff
        service.sessions = [FakeChat.chat("52", "generating"), FakeChat.chat("52", "generating"), FakeChat.chat("52 euros", "complete")]
        let queue = QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), keys: MemoryQueueKey())
        _ = queue.add(QueuedQuestion(id: "a", pcID: "f", workspaceID: 1, text: "How much?"))
        let pc = model(service, queue: queue)
        await pc.sendWaiting()
        #expect(pc.waiting.isEmpty && pc.answered.first?.ending == .writing)
        await until { pc.answered.first?.ending == .whole }
        #expect(service.asked.count == 1)
    }

    @Test func whatBecameOfAWaitingQuestion() async {
        for (status, ending) in [("stopped", AnswerEnding.stopped), ("error", .failed), ("incomplete", .incomplete), ("complete", .whole)] {
            // the connection held, or it broke while the PC was writing
            for mode in [FakeChat.Mode.answer, .cutOff] {
                let service = FakeChat()
                service.mode = mode
                service.sessions = [FakeChat.chat("52", status)]
                let queue = QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), keys: MemoryQueueKey())
                _ = queue.add(QueuedQuestion(id: "a", pcID: "f", workspaceID: 1, text: "How much?"))
                let pc = model(service, queue: queue)
                await pc.sendWaiting()
                await until { pc.answered.first?.ending == ending }
                #expect(service.asked.count == 1, "\(status)")
            }
        }
    }

    /// right after the connection broke the PC has not saved anything yet
    @Test func anAnswerThatIsSavedAMomentLater() async {
        let service = FakeChat()
        service.mode = .cutOff
        service.sessions = [FakeChat.chat(nil, "complete"), FakeChat.chat("52", "incomplete")]
        let queue = QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), keys: MemoryQueueKey())
        _ = queue.add(QueuedQuestion(id: "a", pcID: "f", workspaceID: 1, text: "How much?"))
        let pc = model(service, queue: queue)
        await pc.sendWaiting()
        await until { pc.answered.first?.ending != .writing }
        #expect(pc.answered.first?.ending == .incomplete)
    }

    @Test func anUnfinishedAnswerIsNotShownAsAWholeOne() async {
        let service = FakeChat()
        service.sessions = [FakeChat.chat("52", "incomplete")]
        let chat = model(service).open(ChatSummary(id: 42, title: "Bill"), in: letters)
        await chat.appear()
        #expect(chat.lines.last?.incomplete == true && !chat.isWriting)
    }

    /// today's PC sees only that the connection ended and calls the answer incomplete
    @Test func anAnswerTheUserStoppedStaysStopped() async {
        let service = FakeChat()
        service.mode = .hang
        service.sessions = [FakeChat.chat("52", "generating"), FakeChat.chat("52", "incomplete")]
        let chat = ask(model(service))
        await until { chat.lines.last?.text.isEmpty == false }
        chat.stop()
        await until { !chat.isWriting && chat.lines.last?.stopped == true }
        #expect(chat.lines.last?.incomplete == false)
    }

    @Test func everyQuestionHasItsOwnID() async throws {
        let service = FakeChat()
        let pc = model(service), chat = ask(pc)
        await until { pc.answering == nil && !chat.settling }
        chat.input = "And when?"
        chat.send()
        await until { pc.answering == nil }
        let ids = service.asked.compactMap(\.requestID)
        #expect(ids.count == 2 && Set(ids).count == 2)
        #expect(ids.allSatisfy { $0.wholeMatch(of: #/[A-Za-z0-9-]{1,36}/#) != nil }, "what the PC takes")
    }

    @Test func stoppedBeforeTheFirstWord() async {
        let service = FakeChat()
        service.mode = .hang
        service.sessions = [FakeChat.chat("*[Generation stopped]*", "stopped")]
        let pc = model(service), chat = ask(pc)
        await until { chat.chatID == 42 }
        chat.stop()
        await until { pc.answering == nil && !chat.stopping }
        #expect(chat.lines.last == ChatLine(role: "assistant", text: "", stopped: true), "the PC's English words are not shown")
    }

    /// another workspace chosen in the menu or on the Documents page is for new chats only
    @Test func anOpenChatKeepsItsWorkspace() async {
        let service = FakeChat()
        service.sessions = [FakeChat.chat("52 euros", "complete")]
        let pc = model(service)
        pc.workspaceID = 1
        let old = pc.open(ChatSummary(id: 42, title: "Bill"), in: letters), new = pc.newChat(in: letters)
        await old.appear()
        pc.workspaceID = 2
        for chat in [old, new] {
            chat.input = "And when?"
            #expect(chat.send())
            await until { !chat.isWriting && pc.answering == nil }
        }
        #expect(service.asked.map(\.workspaceID) == [1, 1] && service.asked.first?.chatID == 42)
        #expect(old.workspace == letters && new.workspace == letters && pc.workspaceID == 2)
    }

    private func ask(_ pc: PCModel) -> ChatModel {
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        return chat
    }

    private func model(_ service: FakeChat, queue: QuestionQueue? = nil, limit: Duration = .seconds(5)) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!, queue: queue, retryEvery: .seconds(60),
                pollEvery: .milliseconds(15), pollLimit: limit)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<600 where !done() { try? await Task.sleep(for: .milliseconds(5)) }
        #expect(done())
    }
}

/// counts how often a chat is read
final class CountingChat: FakeChat, @unchecked Sendable {
    private let lock = NSLock()
    private var count = 0
    var fetches: Int { lock.withLock { count } }
    override func session(chatID: Int) async throws -> ChatSession {
        lock.withLock { count += 1 }
        return try await super.session(chatID: chatID)
    }
}
