import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Whether the PC can still be reached, while the app is open and nobody touches it (Android's ConnectionWatch.kt)
@MainActor
struct ConnectionWatchTests {
    /// 2.10 phone test: with pauses of 30 s to 5 minutes the open app noticed only after minutes
    @Test func theQuietChecksStayOftenEnoughToNoticeAPcLeaving() {
        func next(_ pause: Duration, _ changed: Bool = false) -> Duration {
            PCModel.nextPause(pause, changed: changed, first: PCModel.firstCheck, limit: PCModel.longestCheck)
        }
        var pauses = [PCModel.firstCheck]
        for _ in 0..<5 { pauses.append(next(pauses.last!)) }
        #expect(pauses == [.seconds(10), .seconds(15), .seconds(15), .seconds(15), .seconds(15), .seconds(15)])
        #expect(next(.seconds(15), true) == .seconds(10), "after a change it begins again")
    }

    /// with the pauses the app really uses: gone, and back, each within about 15 s, without a restart
    @Test func theOpenAppNoticesInTime() async {
        let service = FakeChat()
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!)
        await pc.refresh()
        let clock = ContinuousClock()
        for (problem, there) in [(Problem.unreachable, false), (nil, true)] {
            service.helloFails = problem
            let from = clock.now
            while pc.reachable != there, clock.now - from < .seconds(20) { try? await Task.sleep(for: .milliseconds(100)) }
            #expect(pc.reachable == there && clock.now - from < .seconds(17))
        }
        #expect(pc.notice == nil && pc.connectionText == String(localized: "connected"))
    }

    @Test func aPcThatComesBackIsNoticedAndReadAgain() async {
        let service = FakeChat()
        service.helloFails = .unreachable
        let pc = model(service)
        await pc.refresh()
        #expect(pc.hello == nil && pc.notice != nil)
        let card = pc.notice
        let asked = service.calls.count
        await until { service.calls.count > asked + 1 }
        #expect(pc.notice == card && pc.hello == nil, "a quiet check changes no card")
        service.helloFails = nil
        await until { pc.workspacesRead && !pc.busy }
        #expect(pc.reachable && pc.connectionText == String(localized: "connected") && pc.workspaces?.count == 2 && pc.notice == nil)
    }

    @Test func aPcThatGoesAwayIsNoticedWithoutACard() async {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        let read = service.calls.filter { $0 == "workspaces" }.count
        let asked = service.calls.count
        await until { service.calls.count > asked }
        #expect(service.calls.filter { $0 == "workspaces" }.count == read, "a PC that was there is asked only for its hello")
        service.helloFails = .unreachable
        await until { pc.hello == nil }
        #expect(pc.connectionText == String(localized: "not_connected") && pc.notice == nil && pc.workspaces?.count == 2)
    }

    @Test func aBusyPcIsNotLost() async {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        service.silent = ["hello"]
        await until { pc.silent }
        #expect(pc.hello != nil && pc.connectionText == String(localized: "connection_busy") && pc.notice == nil)
    }

    // StarkLLM on the PC is starting again or stopped: its phone link answers the hello with "engine-not-ready" (503)

    @Test func aPcWhoseEngineStopsIsNotConnectedAnyMore() async {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        service.helloFails = .notReady
        await until { pc.engineDown }
        #expect(pc.connectionText == String(localized: "pc_engine_down") && pc.notice == nil, "found quietly: no card")
        #expect(!pc.reachable && pc.hello == nil && pc.workspaces?.count == 2 && pc.deadlinesKept, "what is shown stays, as old")
        service.helloFails = nil
        await until { pc.reachable && !pc.busy }
        #expect(!pc.engineDown && pc.connectionText == String(localized: "connected") && pc.notice == nil && !pc.deadlinesKept)
    }

    @Test func aRefreshByHandWhileTheEngineIsDownSaysSo() async {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        service.helloFails = .notReady
        await pc.refresh()
        #expect(pc.connectionText == String(localized: "pc_engine_down") && pc.notice == String(localized: "error_no_answer"))
        // then the PC itself is gone: not "reachable" any more
        service.helloFails = .unreachable
        await pc.refresh()
        #expect(!pc.engineDown && pc.connectionText == String(localized: "not_connected"))
    }

    @Test func anAppOpenedWhileTheEngineIsDownSaysThePcIsThere() async {
        let service = FakeChat()
        service.helloFails = .notReady
        let pc = model(service)
        await pc.refresh()
        #expect(pc.engineDown && pc.connectionText == String(localized: "pc_engine_down") && !pc.reachable)
        service.helloFails = nil
        await until { pc.workspacesRead && !pc.busy }
        #expect(!pc.engineDown && pc.connectionText == String(localized: "connected"))
    }

    /// too many wrong codes or passwords came from this device: the PC refuses it for 10 minutes ("try-later", 429)
    @Test func aPcThatRefusesAfterTooManyTriesSaysSo() async {
        let service = FakeChat(), pc = model(service)
        await pc.refresh()
        service.helloFails = .tooManyTries
        await until { pc.refusal == .tooManyTries }
        #expect(pc.connectionText == String(localized: "pc_too_many_tries") && !pc.engineDown && !pc.reachable && pc.notice == nil)
        await pc.refresh()
        #expect(pc.connectionText == String(localized: "pc_too_many_tries") && pc.notice == String(localized: "error_too_many_tries"))
        service.helloFails = .notReady
        await pc.refresh()
        #expect(pc.engineDown && pc.connectionText == String(localized: "pc_engine_down"))
        service.helloFails = nil
        await until { pc.reachable && !pc.busy }
        #expect(pc.refusal == nil && pc.connectionText == String(localized: "connected"))
    }

    @Test func nothingIsAskedWhileTheAppIsLeftOrThePcIsNotInUse() async {
        for leave in [{ (pc: PCModel) in pc.setActive(false) }, { $0.retire() }, { $0.forgetChoices() }, { $0.transcribing = true }] {
            let service = FakeChat(), pc = model(service)
            await pc.refresh()
            leave(pc)
            let calls = service.calls.count
            try? await Task.sleep(for: .milliseconds(150))
            #expect(service.calls.count == calls)
        }
    }

    @Test func notWhileAnAnswerComesIn() async {
        let service = FakeChat()
        service.mode = .hang
        let pc = model(service)
        await pc.refresh()
        let chat = pc.newChat(in: Workspace(id: 1, name: "Letters"))
        chat.input = "How much?"
        chat.send()
        let calls = service.calls.filter { $0 == "hello" }.count
        try? await Task.sleep(for: .milliseconds(150))
        #expect(service.calls.filter { $0 == "hello" }.count == calls)
        chat.abandon()
    }

    @Test func aPairingThatEndedIsNoticed() async {
        var ended = false
        let service = FakeChat(), pc = model(service) { ended = true }
        await pc.refresh()
        service.helloFails = .unpaired
        await until { ended }
    }

    private func model(_ service: FakeChat, onUnpaired: @escaping () -> Void = {}) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!, checkEvery: .milliseconds(20), checkLimit: .milliseconds(40),
                onUnpaired: onUnpaired)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }
}
