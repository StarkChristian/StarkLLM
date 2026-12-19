import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// The app starts, or comes back, while the PC cannot be reached (#668, #645): what was kept is shown and marked, a
/// question can still be asked for later, and "Connected" is only said after the PC answered.
@MainActor
struct KeptTests {
    private let directory = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    private let keys = MemoryQueueKey()
    private var kept: KeptData { KeptData(directory: directory, keys: keys) }
    private let paired = PairedPC(pcName: "PC", addresses: ["192.168.0.2"], port: 1, fingerprint: "f", deviceID: "d")

    @Test func aStartWithoutThePcShowsWhatWasKept() async throws {
        let prefs = UserDefaults(suiteName: UUID().uuidString)!
        let before = model(FakeChat(), prefs: prefs)
        await before.refresh()
        before.workspaceID = 2
        #expect(before.workspacesRead && !before.deadlinesKept)

        let away = FakeChat()
        away.helloFails = .unreachable
        let queue = QuestionQueue(directory: directory, keys: MemoryQueueKey())
        let pc = model(away, prefs: prefs, queue: queue)
        var fed = false
        pc.onDeadlines = { _ in fed = true }
        #expect(pc.workspaces?.map(\.name) == ["Letters", "Books"] && pc.workspace?.id == 2, "the workspace used last")
        #expect(pc.deadlines?.count == 1 && pc.deadlinesKept && !pc.workspacesRead)
        await pc.refresh()
        #expect(pc.workspaces?.count == 2 && pc.deadlinesKept && !pc.reachable && !fed)
        #expect(pc.connectionText == String(localized: "not_connected"))
        #expect(away.chatsAsked.isEmpty, "the chats of a PC that is away are not asked for")

        // a question can be asked and waits
        away.askFails = .unreachable
        let chat = pc.newChat(in: try #require(pc.workspace))
        chat.input = "Is my rent paid?"
        #expect(chat.send())
        await until { !pc.waiting.isEmpty }
        #expect(pc.waiting.map(\.workspaceID) == [2])

        // the PC is back: its own answer replaces what was kept
        away.helloFails = nil
        await pc.refresh()
        #expect(pc.workspacesRead && !pc.deadlinesKept && pc.reachable && fed)
    }

    @Test func nothingKeptIsAsBefore() async {
        let away = FakeChat()
        away.helloFails = .unreachable
        let pc = model(away)
        #expect(pc.workspaces == nil && pc.deadlines == nil && !pc.deadlinesKept)
        await pc.refresh()
        #expect(pc.workspaces == nil && pc.workspace == nil)
    }

    @Test func whatIsKeptIsSealedAndGoesWithThePairing() async throws {
        let pc = model(FakeChat())
        await pc.refresh()
        let folder = directory.appendingPathComponent("kept")
        let files = try FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)
        #expect(files.count == 1)
        let data = try Data(contentsOf: try #require(files.first))
        #expect(data.range(of: Data("Letters".utf8)) == nil, "not readable in the file")
        #expect(kept.read("another PC") == nil)
        #expect(KeptData(directory: directory, keys: MemoryQueueKey()).read(pc.pc.id) == nil, "not without the key")
        pc.forgetChoices()
        #expect(kept.read(pc.pc.id) == nil)
    }

    @Test func comingBackAsksWhetherThePcIsStillThere() async {
        let service = FakeChat(), pc = model(FakeChat())
        await pc.refresh()
        #expect(pc.reachable)
        let gone = model(service)
        await gone.refresh()
        let calls = service.calls.count
        gone.setActive(false)
        gone.setActive(true)
        await until { service.calls.count > calls && !gone.checking }
        #expect(Array(service.calls.dropFirst(calls)) == ["hello"], "a PC that answers is asked only for its hello")
        #expect(gone.connectionText == String(localized: "connected"))

        service.helloFails = .unreachable
        gone.setActive(false)
        gone.setActive(true)
        await until { gone.hello == nil }
        #expect(gone.connectionText == String(localized: "not_connected") && !gone.reachable)
        #expect(gone.notice == nil, "nobody asked: no card comes up")
        #expect(gone.workspaces?.count == 2, "what was read stays")
    }

    @Test func connectingIsShownWhileThePcIsAskedAndHasALimit() async {
        let service = FakeChat(), pc = model(service, helloLimit: .milliseconds(300))
        await pc.refresh()
        service.helloHangs = true
        let check = Task { await pc.checkConnection() }
        await until { pc.checking }
        #expect(pc.connectionText == String(localized: "pairing_progress") && !pc.reachable, "not the Connected from before")
        await check.value
        #expect(!pc.checking && !pc.reachable && pc.connectionText == String(localized: "connection_busy"))
    }

    private func model(_ service: FakeChat, prefs: UserDefaults = UserDefaults(suiteName: UUID().uuidString)!,
                       queue: QuestionQueue? = nil, helloLimit: Duration = .seconds(20)) -> PCModel {
        PCModel(pc: paired, service: service, prefs: prefs, queue: queue, kept: kept, helloLimit: helloLimit)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }
}
