import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Documents attached in a chat go with its next question (the Android app's FreshUploadsTest.kt)
@MainActor
struct FreshUploadsTests {
    let letters = Workspace(id: 1, name: "Letters")

    @Test func atMostTwentyTheNewestAndEachOnce() {
        var fresh = FreshUploads()
        #expect(fresh.toSend == nil)
        for id in 1...25 { fresh.add(id) }
        fresh.add(10)
        fresh.add(0)        // no document of the PC
        #expect(fresh.ids.count == FreshUploads.max && fresh.ids.last == 10 && Set(fresh.ids).count == fresh.ids.count)
        #expect(!fresh.ids.contains(1) && !fresh.ids.contains(0))
    }

    @Test func aDocumentThatArrivesDuringTheAnswerStays() {
        var fresh = FreshUploads()
        fresh.add(41)
        let sent = fresh.toSend
        fresh.add(42)
        fresh.answered(with: sent)
        #expect(fresh.ids == [42])
        fresh.answered(with: nil)
        #expect(fresh.ids == [42])
    }

    @Test func theyGoWithTheNextQuestionOfThatChatOnly() async {
        let service = FakeChat(), pc = model(service)
        let chat = pc.newChat(in: letters), other = pc.newChat(in: letters)
        chat.attached(41)
        chat.attached(42)
        other.attached(99)
        await ask(chat, "What does it want?")
        #expect(service.asked.last?.freshDocumentIDs == [41, 42] && chat.fresh.ids.isEmpty && other.fresh.ids == [99])
        await ask(chat, "And then?")
        #expect(service.asked.count == 2 && service.asked.last?.freshDocumentIDs == nil)
    }

    @Test func aFailedQuestionKeepsThemForTheNextOne() async {
        let service = FakeChat(), pc = model(service)
        service.mode = .unreachable
        let chat = pc.newChat(in: letters)
        chat.attached(41)
        await ask(chat, "What does it want?")
        #expect(chat.fresh.ids == [41] && chat.input == "What does it want?")
        service.mode = .answer
        await ask(chat, "What does it want?")
        #expect(service.asked.last?.freshDocumentIDs == [41] && chat.fresh.ids.isEmpty)
    }

    @Test func anUploadOfAChatIsNamedAndOneOfNoChatIsNot() async throws {
        let service = FakeChat(), pc = model(service)
        let chat = pc.newChat(in: letters)
        for attachedIn in [nil, chat] {
            let file = try file(), name = file.name
            pc.send(file, to: letters, for: attachedIn)
            await until { pc.upload?.isSending == false }
            #expect(chat.fresh.ids.count == (attachedIn == nil ? 0 : 1))
            #expect(chat.fresh.documents.map(\.name) == (attachedIn == nil ? [] : [name]))
        }
        pc.upload?.cancel()
    }

    @Test func anUploadThatFailedIsNotNamed() async throws {
        let service = FakeChat(), pc = model(service)
        service.uploadFails = .notAllowed
        let chat = pc.newChat(in: letters)
        pc.send(try file(), to: letters, for: chat)
        await until { if case .failed = pc.upload?.phase { true } else { false } }
        #expect(chat.fresh.ids.isEmpty)
    }

    /// a question that waited for the PC still names them, also after a restart; one from an earlier version has none
    @Test func aWaitingQuestionKeepsThem() throws {
        var q = QueuedQuestion(pcID: "f", workspaceID: 1, text: "What does it want?")
        q.freshDocumentIDs = [41]
        #expect(try JSONDecoder().decode(QueuedQuestion.self, from: JSONEncoder().encode(q)).freshDocumentIDs == [41])
        var old = try #require(try JSONSerialization.jsonObject(with: JSONEncoder().encode(q)) as? [String: Any])
        old["freshDocumentIDs"] = nil
        #expect(try JSONDecoder().decode(QueuedQuestion.self, from: JSONSerialization.data(withJSONObject: old)).freshDocumentIDs == nil)
    }

    private func model(_ service: FakeChat) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }

    private func ask(_ chat: ChatModel, _ question: String) async {
        chat.input = question
        chat.send()
        await until { !chat.isAnswering && !chat.settling }
    }

    private func file() throws -> UploadFile {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".txt")
        try Data([1]).write(to: url)
        return try UploadFile.from(url)
    }
}
