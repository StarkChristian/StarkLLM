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
    }

    let info: Info
    private let process: Process
    private let input: Pipe

    static let node: String? = {
        var candidates = [ProcessInfo.processInfo.environment["STARKLLM_NODE"]].compactMap { $0 }
        candidates += [NSHomeDirectory() + "/tools/node/bin/node", "/opt/homebrew/bin/node", "/usr/local/bin/node"]
        return candidates.first { FileManager.default.isExecutableFile(atPath: $0) }
    }()

    static func start() throws -> RelayHarness { try RelayHarness() }

    private init() throws {
        let script = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("relay-harness.js")
        process = Process()
        process.executableURL = URL(fileURLWithPath: try #require(Self.node))
        process.arguments = [script.path]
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

    func allowAway(deviceID: String) async throws {
        var request = URLRequest(url: URL(string: "http://127.0.0.1:\(info.controlPort)/away/\(deviceID)")!)
        request.httpMethod = "POST"
        let (_, response) = try await URLSession.shared.data(for: request)
        #expect((response as? HTTPURLResponse)?.statusCode == 200, "the PC is online at the relay")
    }

    func stop() {
        try? input.fileHandleForWriting.close()
        process.waitUntilExit()
    }
}
#endif
