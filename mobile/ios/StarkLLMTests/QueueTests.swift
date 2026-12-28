import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Questions that wait for the PC: the Android app's QuestionQueueTest.kt, and sending them
@MainActor
struct QueueTests {
    let letters = Workspace(id: 1, name: "Letters")
    let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    let keys = MemoryQueueKey()

    private var queue: QuestionQueue { QuestionQueue(directory: directory, keys: keys) }
    private var file: URL { directory.appendingPathComponent("waiting-questions.sealed") }

    private func q(_ id: String, pc: String = "f") -> QueuedQuestion {
        QueuedQuestion(id: id, pcID: pc, workspaceID: 1, workspaceName: "Letters", text: "Question \(id)")
    }

    // MARK: storage

    @Test func questionsAreKeptSealedAndInOrder() throws {
        #expect(queue.add(q("a")) && queue.add(q("b")))
        #expect(queue.forPC("f").map(\.id) == ["a", "b"])
        let raw = try Data(contentsOf: file)
        #expect(raw.range(of: Data("Question a".utf8)) == nil, "not stored in clear text")
        #expect(try file.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
    }

    @Test func cancelFailAndUnpair() {
        let queue = queue
        _ = [q("a"), q("b", pc: "other"), q("c")].map(queue.add)
        queue.remove("a")
        queue.markFailed("c")
        #expect(queue.forPC("f").map(\.id) == ["c"] && queue.forPC("f")[0].failed)
        queue.removePC("other")
        queue.remove("c")
        #expect(!FileManager.default.fileExists(atPath: file.path), "an empty queue leaves nothing behind")
    }

    @Test func atMostTwentyWait() {
        let queue = queue
        for i in 0..<QuestionQueue.max { #expect(queue.add(q("\(i)"))) }
        #expect(!queue.add(q("one more")))
        #expect(queue.forPC("f").count == QuestionQueue.max)
    }

    @Test func withoutItsKeyNothingIsRead() {
        _ = queue.add(q("a"))
        keys.destroy()
        #expect(queue.forPC("f").isEmpty)
        _ = queue.add(q("b"))
        queue.destroy()
        #expect(!FileManager.default.fileExists(atPath: file.path))
    }

    @Test func aChangedFileIsNotRead() throws {
        _ = queue.add(q("a"))
        var raw = try Data(contentsOf: file)
        raw[raw.count - 1] ^= 1
        try raw.write(to: file)
        #expect(queue.forPC("f").isEmpty)
    }

    @Test func aLockedDeviceDoesNotLoseTheQuestions() {
        let queue = queue
        _ = queue.add(q("a"))
        keys.locked = true
        #expect(queue.forPC("f").isEmpty && !queue.add(q("b")) && !queue.setSending("a", true))
        keys.locked = false
        #expect(queue.forPC("f").map(\.id) == ["a"])
    }

    @Test func whatWasBeingSentWhenTheAppEndedIsNotSentAgain() {
        _ = queue.add(q("a"))
        #expect(queue.setSending("a", true))     // each `queue` is a fresh start of the app
        let found = queue.forPC("f")[0]
        #expect(found.failed && !found.sending)
    }

    @Test func theKeyInTheKeychain() throws {
        let key = KeychainQueueKey(service: "com.starkllm.app.tests.\(UUID().uuidString)")
        #expect(try key.key() == nil)
        let made = try key.create()
        #expect(try key.key() == made)
        key.destroy()
        #expect(try key.key() == nil)
    }

    // MARK: asking and sending

    @Test func aQuestionWaitsAndIsSentWhenThePcAnswers() async {
        let service = FakeChat()
        service.mode = .unreachable
        let queue = queue
        let pc = model(service, queue)
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && !chat.settling }
        #expect(chat.lines.isEmpty && chat.input.isEmpty && chat.waits, "the new chat stays open and shows its question (#572)")
        #expect(pc.waiting.map(\.text) == ["How much?"] && pc.info == String(localized: "queue_saved_ios") && pc.notice == nil)
        service.mode = .answer
        await until { pc.waiting.isEmpty && !pc.answered.isEmpty }
        #expect(pc.answered.map(\.chatID) == [42] && pc.answered[0].question == "How much?")
        #expect(service.asked.count == 2 && service.asked[1].language == PCModel.language)
        #expect(queue.forPC("f").isEmpty && pc.queueSending == nil)
    }

    /// as on Android (#572): the new chat becomes the chat its waiting question was asked in, and shows the answer
    @Test func theNewChatStaysAndShowsTheAnswer() async {
        let service = FakeChat()
        service.mode = .unreachable
        let pc = model(service, queue)
        let chat = pc.newChat(in: letters), other = pc.newChat(in: letters)
        pc.shownChat = chat
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && chat.waits }
        #expect(chat.chatID == nil && pc.waiting.contains(where: chat.shows) && !other.waits, "only in the chat it was asked in")
        service.mode = .answer
        await until { chat.lines.count == 2 }
        #expect(chat.chatID == 42 && chat.title == "Bill" && chat.lines.last?.text == "52 euros" && !chat.waits && chat.kept.isEmpty)
        #expect(other.chatID == nil && other.lines.isEmpty)
    }

    /// two questions asked in one new chat while the PC is off: one chat on the PC, and the second waits for its number
    @Test func twoQuestionsOfOneNewChatBecomeOneChat() async {
        let service = FakeChat()
        service.mode = .unreachable
        let pc = model(service, queue)
        let chat = pc.newChat(in: letters), other = pc.newChat(in: letters)
        for (c, text) in [(chat, "How much?"), (chat, "Until when?"), (other, "Who wrote?")] {
            c.input = text
            c.send()
            await until { !c.isAnswering && pc.waiting.last?.text == text }
        }
        #expect(pc.waiting.allSatisfy { $0.chatID == nil })
        let before = service.asked.count
        service.mode = .answer
        await until { pc.waiting.isEmpty }
        let sent = service.asked.dropFirst(before)
        #expect(sent.map(\.message) == ["How much?", "Until when?", "Who wrote?"])
        #expect(sent.map(\.chatID) == [nil, 42, nil], "another new chat stays its own")
    }

    /// the first one cannot be sent: the second makes the chat, and "Send again" puts the first into it
    @Test func aFailedFirstQuestionJoinsTheChatOfTheSecond() {
        let queue = queue
        var a = q("a"), b = q("b"), c = q("c")
        (a.newChat, b.newChat, c.newChat) = ("one", "one", "two")
        _ = [a, b, c].map(queue.add)
        queue.markFailed("a")
        queue.join("one", to: 7)
        queue.join("one", to: 8)
        #expect(queue.forPC("f").map(\.chatID) == [7, 7, nil], "the first number stays")
    }

    /// the PC is back and a question is asked in the new chat before the waiting one was sent
    @Test func aWaitingQuestionGoesIntoTheChatThatWasMadeMeanwhile() async {
        let service = FakeChat()
        service.mode = .unreachable
        let pc = model(service, queue, every: .seconds(60))
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && chat.waits }
        service.mode = .answer
        chat.input = "Until when?"
        chat.send()
        await until { !chat.isAnswering && chat.chatID == 42 }
        #expect(pc.waiting.map(\.chatID) == [42] && chat.waits)
    }

    @Test func aCancelledQuestionLeavesTheNewChatEmpty() async {
        let service = FakeChat()
        service.mode = .unreachable
        let pc = model(service, queue, every: .seconds(60))
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && chat.waits }
        pc.cancelWaiting(pc.waiting[0].id)
        #expect(!chat.waits && chat.lines.isEmpty && chat.chatID == nil)
    }

    /// M08: the app ends while a question waits; after the next start it is shown again and sent once
    @Test func aWaitingQuestionOutlivesARestartAndIsSentOnce() async {
        let before = FakeChat()
        before.mode = .unreachable
        let first = model(before, queue)
        let chat = first.newChat(in: letters)
        chat.input = "Is my rent paid?"
        chat.send()
        await until { first.waiting.count == 1 }
        first.retire()
        // a new start of the app: a new queue on the same file, a new model of the same PC, the PC reachable again
        let after = FakeChat()
        after.mode = .unreachable
        let again = queue
        let second = model(after, again)
        await until { second.waiting.map(\.text) == ["Is my rent paid?"] }
        after.mode = .answer
        await until { second.waiting.isEmpty && !second.answered.isEmpty }
        #expect(second.answered.map(\.question) == ["Is my rent paid?"])
        #expect(after.asked.filter { $0.message == "Is my rent paid?" }.count == 1, "sent once")
        #expect(before.asked.allSatisfy { $0.message == "Is my rent paid?" } && again.forPC("f").isEmpty)
    }

    @Test func aQuestionThatIsNotKeptSaysWhyAndStaysInTheField() async {
        let service = FakeChat(), keys = MemoryQueueKey()
        service.mode = .unreachable
        let full = QuestionQueue(directory: dir(), keys: keys)
        for i in 0..<QuestionQueue.max { _ = full.add(q("\(i)", pc: "other")) }
        for (queue, why) in [(full, L.format("queue_full_ios", QuestionQueue.max)),
                             (unwritable(), String(localized: "queue_not_kept_ios"))] {
            let pc = model(service, queue)
            let chat = pc.newChat(in: letters)
            chat.input = "How much?"
            chat.send()
            await until { !chat.isAnswering && !chat.settling }
            #expect(pc.notice == why && chat.input == "How much?" && chat.lines.isEmpty && pc.waiting.isEmpty && !chat.waits)
        }
        #expect(L.format("queue_full_ios", QuestionQueue.max).contains(QuestionQueue.max.formatted(.number.grouping(.never))))
    }

    /// its folder is a file, so nothing can be written
    private func unwritable() -> QuestionQueue {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try? Data().write(to: file)
        return QuestionQueue(directory: file, keys: MemoryQueueKey())
    }

    private func dir() -> URL { FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString) }

    @Test func aQuestionThatWentOutDoesNotWait() async {
        let service = FakeChat()
        service.mode = .sentThenLost
        let pc = model(service, queue)
        let chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { !chat.isAnswering && !chat.settling }
        #expect(pc.waiting.isEmpty && chat.lines.last?.failed == true && chat.lines.first?.text == "How much?")
    }

    @Test func aWaitingQuestionThatWentOutIsNotSentAgain() async {
        let service = FakeChat()
        service.mode = .sentThenLost
        let queue = queue
        _ = queue.add(q("a"))
        let pc = model(service, queue)
        await pc.sendWaiting()
        #expect(pc.waiting.first?.failed == true)
        service.mode = .answer
        await pc.sendWaiting()
        #expect(service.asked.count == 1)
    }

    @Test func aRefusedQuestionIsNotTriedAgainAndTheNextOneIsSent() async {
        let service = FakeChat()
        service.askFails = .notAllowed
        let queue = queue
        _ = queue.add(q("a"))
        let pc = model(service, queue)
        await pc.sendWaiting()
        service.askFails = nil
        _ = queue.add(q("b"))
        await pc.sendWaiting()
        #expect(pc.waiting.map(\.id) == ["a"] && pc.answered.map(\.id) == ["b"])
    }

    @Test func whatPassesKeepsAQuestionWaiting() async {
        // the PC starts (the phone link is there before its engine), nobody is signed in there, another Wi-Fi
        for passes in [Problem.notReady, .tooManyTries, .notSignedIn, .wrongPC, .pcOffline] {
            let service = FakeChat(), queue = QuestionQueue(directory: dir(), keys: MemoryQueueKey())
            service.askFails = passes
            _ = queue.add(q("a"))
            let pc = model(service, queue)
            await pc.sendWaiting()
            #expect(pc.waiting.first?.failed == false && pc.notice == nil, "\(passes)")
            #expect(pc.refusal == (passes.refusesForNow ? passes : nil) && !pc.reachable, "\(passes)")
            service.askFails = nil
            await until { pc.waiting.isEmpty && pc.answered.map(\.id) == ["a"] }
            pc.retire()
        }
    }

    @Test func whileAQuestionWaitsTheLineFollowsTheEngine() async {
        let service = FakeChat(), queue = queue
        service.helloFails = .unreachable
        _ = queue.add(q("a"))
        let pc = model(service, queue)
        await pc.refresh()
        #expect(pc.connectionText == String(localized: "not_connected"))
        service.helloFails = .notReady       // the PC is back, StarkLLM on it is still starting
        await until { pc.engineDown }
        #expect(pc.connectionText == String(localized: "pc_engine_down"))
        service.signedIn = false
        service.helloFails = nil             // it runs, and nobody is signed in there
        await until { !pc.engineDown }
        #expect(service.asked.isEmpty && pc.waiting.first?.failed == false)
        service.signedIn = true
        await until { pc.waiting.isEmpty && pc.reachable }
    }

    @Test func whileNobodyIsSignedInThePcIsAskedQuietly() async {
        let service = FakeChat(), queue = queue
        service.signedIn = false
        _ = queue.add(q("a"))
        let pc = model(service, queue)
        await pc.refresh()
        pc.notice = nil      // closed by the user
        let before = service.calls.count
        await until { service.calls.count > before + 2 }
        #expect(pc.notice == nil && service.asked.isEmpty && pc.waiting.first?.failed == false)
        service.signedIn = true
        await until { pc.waiting.isEmpty && pc.workspaces != nil }
    }

    @Test func sendAgainIsByHandAndOnce() async {
        let service = FakeChat(), queue = queue
        service.mode = .sentThenLost
        _ = queue.add(q("a"))
        let pc = model(service, queue)
        await pc.sendWaiting()
        #expect(pc.waiting.first?.failed == true && pc.waiting.first?.interrupted == true)
        service.mode = .answer
        try? await Task.sleep(for: .milliseconds(120))
        #expect(service.asked.count == 1, "never by itself")
        pc.sendAgain("a")
        await until { pc.waiting.isEmpty }
        #expect(service.asked.count == 2 && pc.answered.map(\.id) == ["a"])
    }

    @Test func aRefusedQuestionSaysSo() async {
        let service = FakeChat(), queue = queue
        service.askFails = .notAllowed
        _ = queue.add(q("a"))
        let pc = model(service, queue)
        await pc.sendWaiting()
        #expect(pc.waiting.first?.interrupted == false)
    }

    @Test func aQuestionOfAnEarlierVersionIsStillRead() throws {
        let old = #"[{"id":"a","pcID":"f","workspaceID":1,"workspaceName":"","text":"T","useKnowledgeBase":false,"askedAt":0,"failed":true,"sending":false}]"#
        let items = try JSONDecoder().decode([QueuedQuestion].self, from: Data(old.utf8))
        #expect(items.first?.failed == true && items.first?.interrupted == nil)
    }

    @Test func aLateNotPairedOfAPcThatIsNotUsedAnyMoreDoesNothing() async {
        var unpaired = 0
        let service = FakeChat()
        service.helloFails = .unpaired
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!, queue: queue) { unpaired += 1 }
        pc.retire()
        await pc.refresh()
        #expect(unpaired == 0)
    }

    @Test func aCutOffAnswerCountsAsArrived() async {
        let service = FakeChat()
        service.mode = .cutOff
        let queue = queue
        _ = queue.add(q("a"))
        let pc = model(service, queue)
        await pc.sendWaiting()
        #expect(pc.waiting.isEmpty && pc.answered.map(\.chatID) == [42] && service.asked.count == 1)
    }

    @Test func nothingIsSentWhileTheAppIsLeftOrAnotherPcIsUsed() async {
        let service = FakeChat()
        let queue = queue
        _ = queue.add(q("a"))
        _ = queue.add(q("b", pc: "other"))
        let pc = model(service, queue, every: .seconds(60))
        pc.setActive(false)
        await pc.sendWaiting()
        #expect(service.asked.isEmpty)
        pc.setActive(true)
        await until { pc.waiting.isEmpty }
        #expect(service.asked.map(\.message) == ["Question a"])
        #expect(queue.forPC("other").count == 1)
    }

    @Test func cancelAndUnpairDropTheQuestions() async {
        let service = FakeChat()
        let queue = queue
        _ = queue.add(q("a"))
        _ = queue.add(q("b"))
        let pc = model(service, queue, every: .seconds(60))
        pc.cancelWaiting("a")
        #expect(pc.waiting.map(\.id) == ["b"])
        pc.forgetChoices()
        await pc.sendWaiting()
        #expect(queue.forPC("f").isEmpty && service.asked.isEmpty)
    }

    private func model(_ service: FakeChat, _ queue: QuestionQueue, every: Duration = .milliseconds(30)) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!, queue: queue, retryEvery: every)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }
}
