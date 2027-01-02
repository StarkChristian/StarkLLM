#if os(macOS)
import Foundation
import Testing
@testable import StarkLink
import StarkCore

/// Away from home through the real relay (relay/server.js) to the real phone link (desktop/phonelink.js and
/// phone-relay.js), started by Tests/relay-harness.js with Node on this Mac, as relay/e2e.test.js does it with a phone
/// written in Node. Pairing at home, then: hello and a call through the relay, pairing refused through the relay,
/// another certificate refused through the relay. Needs Node and `npm ci` in relay/; skipped where there is no Node
/// (the iOS Simulator cannot start programs).
@Suite(.serialized, .enabled(if: RelayHarness.node != nil, "Node.js not found (set STARKLLM_NODE)"))
struct RelayTests {
    @Test func aPhoneAwayFromHomeReachesItsPcThroughTheRelay() async throws {
        let harness = try RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info

        // pairing at home: the phone link's own port, with the pinned certificate
        let atHome = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
        let paired = try await atHome.pair(code: pc.code, deviceName: "iPhone (test)")
        try await harness.allowAway(deviceID: paired.deviceID)

        // away: no home address answers, the relay does
        let routes = Recorder()
        let away = try PhoneLink(addresses: ["no-such-pc.invalid"], port: pc.homePort, fingerprint: pc.fingerprint,
                                 token: paired.token, onRouteChanged: { routes.add($0.rawValue) })
        await away.setRelayForTesting(url: pc.relayURL, id: pc.relayID)
        let hello = try await away.hello()
        #expect(hello.viaRelay)
        #expect(hello.route == .relay)
        #expect(await away.route == .relay)
        #expect(routes.values == ["relay"])
        let workspaces = try await away.workspaces()
        #expect(workspaces.map(\.name) == ["Briefe"])

        // a document larger than the relay's 1 MB per message goes in several frames (the relay closes larger ones)
        let photo = Data((0..<(2_500_000)).map { UInt8(truncatingIfNeeded: $0) })
        let upload = try await away.checked(.multipart("/api/v1/documents/1/upload", file: photo, fileName: "brief.jpg",
                                                       mimeType: "image/jpeg"))
        #expect(String(decoding: upload, as: UTF8.self).contains("/api/v1/documents/1/upload"))

        // the same from a file, in pieces
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try photo.write(to: file)
        defer { try? FileManager.default.removeItem(at: file) }
        let pieces = Numbers()
        _ = try await away.checked(.upload("/api/v1/documents/1/upload", file: file, fileName: "brief.jpg", mimeType: "image/jpeg",
                                           onProgress: { pieces.add($0) }))
        #expect(pieces.values.last == 1)

        // the same with four home addresses that say nothing (a firewall): each is tried once, then the relay answers
        let silent = SilentHome()
        let behind = try PhoneLink(addresses: (1...4).map { "192.168.0.\($0)" }, port: pc.homePort, fingerprint: pc.fingerprint, token: paired.token)
        await behind.setHomeForTesting { silent.at($0) }
        await behind.setRelayForTesting(url: pc.relayURL, id: pc.relayID)
        #expect(try await behind.hello().route == .relay)
        #expect(silent.tries.count == 4 && silent.tries.reduce(0) { $0 + $1.ms } <= 10_000)

        // pairing never through the relay
        await #expect {
            _ = try await away.pair(code: pc.code, deviceName: "x")
        } throws: { ($0 as? APIError)?.problem == .pairAtHome }

        // a relay that connects to a device with another certificate gets nothing from the phone
        let otherPin = Pin.fingerprint(ofCertificateDER: try TestCertificate().der)
        let wrong = try PhoneLink(addresses: ["no-such-pc.invalid"], port: pc.homePort, fingerprint: otherPin, token: paired.token)
        await wrong.setRelayForTesting(url: pc.relayURL, id: pc.relayID)
        await #expect {
            _ = try await wrong.hello()
        } throws: { ($0 as? APIError)?.problem == .wrongPC }
    }

    @Test func aPcStillAtItsEarlierIdIsReachedWithoutPairingAgain() async throws {
        let harness = try RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info
        let atHome = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
        let paired = try await atHome.pair(code: pc.code, deviceName: "iPhone (test)")
        try await harness.allowAway(deviceID: paired.deviceID)
        let away = try PhoneLink(addresses: ["no-such-pc.invalid"], port: pc.homePort, fingerprint: pc.fingerprint, token: paired.token)
        let unknown = String(repeating: "N", count: 22)

        // the real relay answers 404 for the new id: the earlier one is asked
        await away.setRelayForTesting(url: pc.relayURL, id: unknown, earlier: pc.relayID)
        #expect(try await away.hello().route == .relay)
        #expect(try await away.workspaces().map(\.name) == ["Briefe"])

        // the PC is at its new id
        await away.setRelayForTesting(url: pc.relayURL, id: pc.relayID, earlier: unknown)
        #expect(try await away.hello().route == .relay)

        // at neither
        await away.setRelayForTesting(url: pc.relayURL, id: unknown, earlier: String(repeating: "M", count: 22))
        await #expect {
            _ = try await away.hello()
        } throws: { ($0 as? APIError)?.problem == .unreachableAway }
    }

    // MARK: the states of a pairing, against the real phone link

    @Test func codesThatAreWrongUsedOrTooOld() async throws {
        let harness = try RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info
        let phone = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
        func problem(_ code: String) async -> Problem? {
            do { _ = try await phone.pair(code: code, deviceName: "x"); return nil } catch { return (error as? APIError)?.problem }
        }
        #expect(await problem(String(repeating: "x", count: 22)) == .wrongCode)
        #expect(await problem(pc.code) == nil, "a wrong code does not close the pairing")
        #expect(await problem(pc.code) == .codeClosed, "each code is for one device")
        let next = try await harness.pc("code")
        try await harness.pc("expire")
        #expect(await problem(next) == .codeClosed)
        // too many tries from here: the PC is there and refuses for now
        let last = try await harness.pc("code")
        for _ in 0..<20 { _ = await problem(String(repeating: "y", count: 22)) }
        #expect(await problem(last) == .tooManyTries)
    }

    @Test func thePersonAtThePcDecides() async throws {
        let harness = try await RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info
        let phone = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
        func problem(_ code: String) async -> Problem? {
            do { _ = try await phone.pair(code: code, deviceName: "x", nonce: PairMatch.nonce()); return nil }
            catch { return (error as? APIError)?.problem }
        }

        // both sides show the same six digits; the phone leaves: nothing is asked any more, and the code stays open
        _ = try await harness.pc("pairing/wait")
        let nonce = PairMatch.nonce()
        let asking = Task { try await phone.pair(code: pc.code, deviceName: "one", nonce: nonce) }
        let shown = try await harness.pc("asked")
        #expect(shown == PairMatch.code(pairingCode: pc.code, fingerprint: pc.fingerprint, nonce: nonce))
        #expect(await problem(pc.code) == .pairingBusy, "one request at a time")
        asking.cancel()
        await #expect(throws: (any Error).self) { _ = try await asking.value }
        _ = try await harness.pc("no-request")
        _ = try await harness.pc("pairing/allow")
        #expect(await problem(pc.code) == nil, "the same code after Cancel")

        _ = try await harness.pc("pairing/refuse")
        let next = try await harness.pc("code")
        #expect(await problem(next) == .pairingRefused)
        #expect(await problem(next) == .codeClosed)
    }

    @Test func aSecondPhoneAndTheSameOneAgain() async throws {
        let harness = try RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info
        func link(_ token: String?) throws -> PhoneLink {
            try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: token)
        }
        let one = try await link(nil).pair(code: pc.code, deviceName: "one")
        let two = try await link(nil).pair(code: try await harness.pc("code"), deviceName: "two")
        #expect(try await link(one.token).hello().deviceID == one.deviceID)
        #expect(try await link(two.token).hello().deviceID == two.deviceID)
        // the first pairs again: its earlier token is gone, the other phone is not touched
        let again = try await link(nil).pair(code: try await harness.pc("code"), deviceName: "one", replaces: one.deviceID,
                                             replacesToken: one.token)
        #expect(await problem(try link(one.token)) == .unpaired)
        #expect(try await link(again.token).hello().signedIn)
        #expect(try await link(two.token).hello().signedIn)
        try await harness.pc("remove/\(two.deviceID)")
        #expect(await problem(try link(two.token)) == .unpaired)
        #expect(await problem(try link(again.token)) == nil)
    }

    @Test func aPcThatStartsHasNobodySignedInOrIsOffline() async throws {
        let harness = try RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info
        let token = try await PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
            .pair(code: pc.code, deviceName: "x").token
        let phone = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: token)
        func asking() async -> APIError? {
            do { _ = try await phone.ask(ChatRequest(workspaceID: 1, message: "?"), onText: { _ in }); return nil } catch { return error as? APIError }
        }
        try await harness.pc("engine/off")
        // the app then says that StarkLLM is not running there, not "Connected"
        await #expect("hello is refused as well while the engine is down") {
            _ = try await phone.hello()
        } throws: { ($0 as? APIError)?.problem == .notReady }
        var error = await asking()
        #expect(error?.problem == .notReady && error?.staysWaiting == true)
        try await harness.pc("engine/on")
        #expect(try await phone.hello().signedIn)
        try await harness.pc("account/out")
        #expect(try await !phone.hello().signedIn)
        error = await asking()
        #expect(error?.problem == .notSignedIn && error?.staysWaiting == true)
        try await harness.pc("account/in")
        #expect(await asking() == nil)
        try await harness.pc("offline")
        error = await asking()
        #expect(error?.problem == .unreachable && error?.staysWaiting == true && error?.problem.removesPairing == false)
    }

    /// 200 questions with their answers, a few of them stopped: nothing is left behind
    @Test func twoHundredQuestionsLeaveNothing() async throws {
        let harness = try RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info
        let token = try await PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
            .pair(code: pc.code, deviceName: "x").token
        weak var gone: PhoneLink?
        func round(_ n: Int) async throws {
            let phone = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: token)
            gone = phone
            for i in 0..<n {
                let ask = Task { try await phone.ask(ChatRequest(workspaceID: 1, message: "How much?"), onText: { _ in }) }
                if i % 10 == 9 {
                    try await Task.sleep(for: .milliseconds(8))
                    ask.cancel()
                    _ = try? await ask.value
                } else {
                    #expect(try await ask.value == 42)
                }
            }
        }
        try await round(40)       // what is made once
        let files = Self.openFiles, before = Self.memory
        try await round(200)
        try await Task.sleep(for: .milliseconds(500))
        let grown = Self.memory - before
        #expect(gone == nil, "the connection object is gone")
        // of the whole process: only meaningful when no other test runs beside it
        // (LEAKS=1 swift test --filter twoHundredQuestions)
        guard ProcessInfo.processInfo.environment["LEAKS"] != nil else { return }
        print("grown \(grown / 1024) KB, open files \(files) -> \(Self.openFiles)")
        #expect(grown < 8 << 20)
        #expect(Self.openFiles <= files + 3, "no socket stays open")
    }

    private static var openFiles: Int { (0..<1024).filter { fcntl($0, F_GETFD) != -1 }.count }

    /// what this process uses, in bytes
    private static var memory: Int {
        var info = task_vm_info_data_t()
        var count = mach_msg_type_number_t(MemoryLayout<task_vm_info_data_t>.size / MemoryLayout<natural_t>.size)
        _ = withUnsafeMutablePointer(to: &info) {
            $0.withMemoryRebound(to: integer_t.self, capacity: Int(count)) { task_info(mach_task_self_, task_flavor_t(TASK_VM_INFO), $0, &count) }
        }
        return Int(info.phys_footprint)
    }

    private func problem(_ link: PhoneLink) async -> Problem? {
        do { _ = try await link.hello(); return nil } catch { return (error as? APIError)?.problem }
    }

    @Test func aPcThatIsNotAtTheRelayIsUnreachable() async throws {
        let harness = try RelayHarness.start()
        defer { harness.stop() }
        let pc = harness.info
        // away from home is off on the PC: the relay refuses the phone (404) before anything is stored
        let link = try PhoneLink(addresses: ["no-such-pc.invalid"], port: pc.homePort, fingerprint: pc.fingerprint, token: "T")
        await link.setRelayForTesting(url: pc.relayURL, id: pc.relayID)
        await #expect {
            _ = try await link.hello()
        } throws: { ($0 as? APIError)?.problem == .unreachableAway }
    }
}

/// Starts Tests/relay-harness.js and reads the line it prints
final class RelayHarness: @unchecked Sendable {
    struct Info: Decodable {
        let homePort: Int
        let relayURL: String
        let relayID: String
        let fingerprint: String
        let code: String
        let controlPort: Int
        let stunPort: Int
    }

    let info: Info
    private let process: Process
    private let input: Pipe

    static let node: String? = {
        var candidates = [ProcessInfo.processInfo.environment["STARKLLM_NODE"]].compactMap { $0 }
        candidates += [NSHomeDirectory() + "/tools/node/bin/node", "/opt/homebrew/bin/node", "/usr/local/bin/node"]
        return candidates.first { FileManager.default.isExecutableFile(atPath: $0) }
    }()

    /// `direct`: the PC offers the direct UDP way (a STUN stand-in on this machine, `info.stunPort`)
    static func start(direct: Bool = false) throws -> RelayHarness { try RelayHarness(direct: direct) }

    private init(direct: Bool) throws {
        let script = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("relay-harness.js")
        process = Process()
        process.executableURL = URL(fileURLWithPath: try #require(Self.node))
        process.arguments = [script.path] + (direct ? ["--direct"] : [])
        input = Pipe()
        let output = Pipe()
        process.standardInput = input
        process.standardOutput = output
        try process.run()
        var line = Data()
        while true {
            let byte = output.fileHandleForReading.readData(ofLength: 1)
            if byte.isEmpty || byte == Data("\n".utf8) { break }
            line.append(byte)
        }
        info = try JSONDecoder().decode(Info.self, from: line)
    }

    @discardableResult
    func pc(_ what: String) async throws -> String {
        var request = URLRequest(url: URL(string: "http://127.0.0.1:\(info.controlPort)/\(what)")!)
        request.httpMethod = "POST"
        let (data, response) = try await URLSession.shared.data(for: request)
        #expect((response as? HTTPURLResponse)?.statusCode == 200, "\(what)")
        return String(decoding: data, as: UTF8.self)
    }

    func allowAway(deviceID: String) async throws {
        var request = URLRequest(url: URL(string: "http://127.0.0.1:\(info.controlPort)/away/\(deviceID)")!)
        request.httpMethod = "POST"
        let (_, response) = try await URLSession.shared.data(for: request)
        #expect((response as? HTTPURLResponse)?.statusCode == 200, "the PC is online at the relay")
    }

    func stop() {
        try? input.fileHandleForWriting.close()
        // not waitUntilExit: it waits in the thread's run loop and can miss the end there for ever
        for _ in 0..<500 where process.isRunning { usleep(10_000) }
        if process.isRunning { kill(process.processIdentifier, SIGKILL) }
    }
}
#endif
