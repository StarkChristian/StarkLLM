#if os(macOS)
import Foundation
import Testing
@testable import StarkLink
import StarkCore

/// The direct UDP way end to end against the real PC side (desktop/phonelink.js, phone-direct.js, udp-direct.js) and the
/// real relay, all on this Mac (Tests/relay-harness.js --direct, as relay/direct.test.js sets them up): after an answer
/// through the relay the phone asks for the offer, learns its address from a STUN stand-in, swaps candidates with the PC
/// inside the pinned TLS through the relay, punches, and from then on its requests go directly over the UDP stream,
/// on one kept connection. The relay's switch (direct-off) stops new direct ways; the relay answers then.
@Suite(.serialized, .enabled(if: RelayHarness.node != nil, "Node.js not found (set STARKLLM_NODE)"))
struct UdpDirectTests {
    static func loopbackUDP(_ stunPort: Int) -> UDPConfig {
        UDPConfig(stun: [DirectAddress(host: "127.0.0.1", port: stunPort)], peerAllowed: { $0 == "127.0.0.1" },
                  bindHost: "127.0.0.1", budget: .seconds(3))
    }

    static func waitFor(_ seconds: Double, _ done: () async -> Bool) async throws {
        let end = Date().addingTimeInterval(seconds)
        while !(await done()) && Date() < end { try await Task.sleep(for: .milliseconds(50)) }
    }

    @Test func awayFromHomeThePhoneGoesDirectOverUDPAndKeepsTheConnection() async throws {
        let harness = try RelayHarness.start(direct: true)
        defer { harness.stop() }
        let pc = harness.info
        let atHome = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
        let paired = try await atHome.pair(code: pc.code, deviceName: "iPhone (test)")
        try await harness.allowAway(deviceID: paired.deviceID)

        let routes = Recorder()
        let away = try PhoneLink(addresses: ["no-such-pc.invalid"], port: pc.homePort, fingerprint: pc.fingerprint,
                                 token: paired.token, onRouteChanged: { routes.add($0.rawValue) }, tryDirect: true)
        await away.setRelayForTesting(url: pc.relayURL, id: pc.relayID)
        await away.setUDPForTesting(Self.loopbackUDP(pc.stunPort))

        // the first answer comes through the relay; the direct way is looked for after it, in the background
        #expect(try await away.hello().route == .relay)
        try await Self.waitFor(15) { await away.hasDirect }
        #expect(await away.hasDirect)
        #expect(await away.route == .direct)
        #expect(routes.values == ["relay", "direct"])

        // from now on directly, on the connection the hello left open
        #expect(await away.keptCount == 1)
        #expect(try await away.hello().route == .direct)
        #expect(try await away.workspaces().map(\.name) == ["Briefe"])
        #expect(await away.keptCount == 1)
        #expect(await away.udpConnects == 1, "one punch, one connection, used again")

        // a document of 2.5 MB and a streamed answer over the UDP stream
        let photo = Data((0..<(2_500_000)).map { UInt8(truncatingIfNeeded: $0 &* 7) })
        let upload = try await away.checked(.multipart("/api/v1/documents/1/upload", file: photo, fileName: "brief.jpg",
                                                       mimeType: "image/jpeg"))
        #expect(!upload.isEmpty)
        let text = Recorder()
        _ = try await away.ask(ChatRequest(workspaceID: 1, message: "Wie viel?")) { text.add($0) }
        #expect(text.values.last?.contains("52 euros") == true)
        #expect(await away.route == .direct)

        // the relay's switch: the PC offers no new direct way; after a network change the relay answers
        try await harness.pc("direct-off")
        await away.networkChanged()
        #expect(!(await away.hasDirect))
        #expect(await away.keptCount == 0)
        #expect(try await away.hello().route == .relay)
        try await Task.sleep(for: .seconds(2))
        #expect(!(await away.hasDirect), "direct-off: the offer is refused, the relay stays the way")
        #expect(try await away.hello().route == .relay)

        // on again: the next try (after a network change) finds the direct way again
        try await harness.pc("direct-on")
        await away.networkChanged()
        #expect(try await away.hello().route == .relay)
        try await Self.waitFor(15) { await away.hasDirect }
        #expect(await away.hasDirect)
    }

    @Test func withoutTryingTheAppStaysOnTheRelayAndTheTestsOnTheirOwnMachine() async throws {
        let harness = try RelayHarness.start(direct: true)
        defer { harness.stop() }
        let pc = harness.info
        let atHome = try PhoneLink(addresses: ["127.0.0.1"], port: pc.homePort, fingerprint: pc.fingerprint, token: nil)
        let paired = try await atHome.pair(code: pc.code, deviceName: "iPhone (test)")
        try await harness.allowAway(deviceID: paired.deviceID)
        let away = try PhoneLink(addresses: ["no-such-pc.invalid"], port: pc.homePort, fingerprint: pc.fingerprint,
                                 token: paired.token)
        await away.setRelayForTesting(url: pc.relayURL, id: pc.relayID)
        #expect(try await away.hello().route == .relay)
        try await Task.sleep(for: .seconds(1))
        #expect(!(await away.hasDirect))
    }
}
#endif
