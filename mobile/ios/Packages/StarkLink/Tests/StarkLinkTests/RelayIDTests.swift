import CryptoKit
import Foundation
import NIOCore
import NIOPosix
import NIOWebSocket
import Testing
@testable import StarkLink
import StarkCore

/// The PC names its own id at the relay in its hello (`relay_id`; `relay_url` for a pairing without a relay): every case of
/// desktop/test/fixtures/relay-id-move.json, with a stand-in for the PC and one for the relay.
@Suite(.serialized)
struct RelayIDTests {
    struct Link: Decodable, Equatable {
        var relayUrl: String?, relayId: String?, oldRelayId: String?
        var ids: RelayIDs? { RelayIDs(current: relayId, earlier: oldRelayId) }
    }
    struct HelloCase: CustomTestStringConvertible, Sendable {
        var name: String, link: Link, then: Link
        /// the fields of the hello as they are in the file: some are no text at all
        var fields: String
        var testDescription: String { name }
    }
    struct ConnectCase: Decodable, CustomTestStringConvertible, Sendable {
        var name: String, link: Link, answers: [String: String], tried: [String], then: Link
        var testDescription: String { name }
    }

    private static let file: Data = {
        var root = URL(fileURLWithPath: #filePath)
        while !FileManager.default.fileExists(atPath: root.appendingPathComponent("desktop/test/fixtures/relay-id-move.json").path) {
            precondition(root.path != "/", "desktop/test/fixtures/relay-id-move.json is missing")
            root.deleteLastPathComponent()
        }
        return try! Data(contentsOf: root.appendingPathComponent("desktop/test/fixtures/relay-id-move.json"))
    }()
    static let hellos: [HelloCase] = {
        struct Known: Decodable { var hello: [Item]; struct Item: Decodable { var name: String, link: Link, then: Link } }
        let known = try! JSONDecoder().decode(Known.self, from: file).hello
        let raw = (try! JSONSerialization.jsonObject(with: file) as! [String: Any])["hello"] as! [[String: Any]]
        return zip(known, raw).map { item, raw in
            let fields = String(decoding: try! JSONSerialization.data(withJSONObject: raw["hello"]!), as: UTF8.self).dropFirst().dropLast()
            return HelloCase(name: item.name, link: item.link, then: item.then, fields: fields.isEmpty ? "" : "," + fields)
        }
    }()
    static let connects: [ConnectCase] = {
        struct Known: Decodable { var connect: [ConnectCase] }
        return try! JSONDecoder().decode(Known.self, from: file).connect
    }()

    @Test func theFileHasItsCases() {
        #expect(Self.hellos.count >= 21 && Self.connects.count >= 8)
    }

    @Test(arguments: hellos) func hello(_ c: HelloCase) async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        pc.helloExtra = c.fields
        let kept = Kept()
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "T", relayURL: c.link.relayUrl,
                                 relayID: c.link.relayId, earlierRelayID: c.link.oldRelayId, keepRelayIDs: { kept.add($0, $1) })
        #expect(try await link.hello().pcName == "Demo-PC", "the hello itself is good")
        #expect(await link.relayIDs == c.then.ids)
        #expect(await link.relayURL == c.then.relayUrl)
        _ = try await link.hello()
        #expect(kept.values == (c.then == c.link ? [] : [c.then.ids]), "stored once, and only when something changed")
        #expect(kept.urls == (c.then.relayUrl == c.link.relayUrl ? [] : [c.then.relayUrl]), "an address only for a pairing without one")
    }

    @Test(arguments: connects) func connect(_ c: ConnectCase) async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        pc.wrongDevice = c.answers.values.contains("403")
        let relay = try await FakeRelay(answers: c.answers, pcPort: pc.port)
        defer { relay.stop() }
        let kept = Kept()
        let link = try PhoneLink(addresses: [], port: pc.port, fingerprint: pc.pin, token: "T", keepRelayIDs: { kept.add($0, $1) })
        await link.setRelayForTesting(url: "ws://127.0.0.1:\(relay.port)", id: try #require(c.link.relayId), earlier: c.link.oldRelayId)
        let answered = try? await link.hello()
        #expect((answered != nil) == c.tried.contains { c.answers[$0] == "200" })
        // a read whose connection was closed is asked once more; an answer of the PC or a 404 is final
        #expect(relay.asked == c.tried || (c.answers.values.contains("timeout") && relay.asked == c.tried + c.tried))
        #expect(await link.relayIDs == c.then.ids)
        #expect(kept.values == (c.then == c.link ? [] : [c.then.ids]))
    }

    @Test func idsThatCannotBeStoredAreNotUsed() async throws {
        let old = String(repeating: "O", count: 22), new = String(repeating: "N", count: 22)
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        pc.helloExtra = #","relay_id":"\#(new)""#
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "T",
                                 relayURL: "wss://relay.starkllm.com", relayID: old, keepRelayIDs: { _, _ in false })
        _ = try await link.hello()
        #expect(await link.relayIDs == RelayIDs(current: old))
        // nor a relay for a pairing without one
        pc.helloExtra += #","relay_url":"wss://relay.starkllm.com""#
        let home = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "T", keepRelayIDs: { _, _ in false })
        _ = try await home.hello()
        #expect(await home.relayIDs == nil)
    }

    @Test func anotherRefusalIsNoReasonForTheEarlierId() async throws {
        let old = String(repeating: "O", count: 22), new = String(repeating: "N", count: 22)
        let relay = try await FakeRelay(answers: [old: "200"], refusal: "429 Too Many Requests", pcPort: 9)
        defer { relay.stop() }
        let route = RelayRoute(base: "ws://127.0.0.1:\(relay.port)", ids: try #require(RelayIDs(current: new, earlier: old)), plainForTesting: true)
        await #expect(throws: LinkError.self) {
            try await RelayTry(route).connect(group: MultiThreadedEventLoopGroup.singleton, timeout: .seconds(5)).close()
        }
        #expect(relay.asked == [new])
    }
}

private final class Kept: @unchecked Sendable {
    private let lock = NSLock()
    private var all: [(ids: RelayIDs?, url: String?)] = []
    var values: [RelayIDs?] { lock.withLock { all.map(\.ids) } }
    /// the addresses that came with them
    var urls: [String?] { lock.withLock { all.map(\.url).filter { $0 != nil } } }
    func add(_ ids: RelayIDs, _ url: String?) -> Bool { lock.withLock { all.append((ids, url)) }; return true }
}

/// A relay (relay/server.js): an id with "200" or "403" gets the WebSocket, "ready" and the bytes of the PC; "timeout" is
/// closed with 4504 instead of "ready"; every other id is refused. It writes down who was asked.
private final class FakeRelay: @unchecked Sendable {
    private let lock = NSLock()
    private var _asked: [String] = []
    private var channel: Channel?
    private let answers: [String: String], refusal: String

    var asked: [String] { lock.withLock { _asked } }
    var port: Int { channel?.localAddress?.port ?? 0 }

    init(answers: [String: String], refusal: String = "404 Not Found", pcPort: Int) async throws {
        self.answers = answers
        self.refusal = refusal
        channel = try await ServerBootstrap(group: MultiThreadedEventLoopGroup.singleton)
            .childChannelInitializer { child in
                child.eventLoop.makeCompletedFuture {
                    try child.pipeline.syncOperations.addHandler(Upgrade(pcPort: pcPort) { [weak self] in self?.answer($0) ?? ("", "404") })
                }
            }
            .bind(host: "127.0.0.1", port: 0)
            .get()
    }

    func stop() { channel?.close(promise: nil) }

    /// what goes back for a request, and what then happens on the connection
    private func answer(_ request: String) -> (text: String, then: String) {
        let id = request.split(separator: " ").dropFirst().first?.split(separator: "=").last.map(String.init) ?? ""
        lock.withLock { _asked.append(id) }
        guard let then = answers[id], then != "404" else {
            return ("HTTP/1.1 \(refusal)\r\nContent-Length: 0\r\nConnection: close\r\n\r\n", "404")
        }
        let key = request.split(separator: "\r\n").first { $0.lowercased().hasPrefix("sec-websocket-key:") }
            .map { $0.split(separator: ":", maxSplits: 1)[1].trimmingCharacters(in: .whitespaces) } ?? ""
        let accept = Data(Insecure.SHA1.hash(data: Data((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").utf8))).base64EncodedString()
        return ("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: \(accept)\r\n\r\n", then)
    }

    private final class Upgrade: ChannelInboundHandler, RemovableChannelHandler, @unchecked Sendable {
        typealias InboundIn = ByteBuffer
        typealias OutboundOut = ByteBuffer
        private let pcPort: Int
        private let answer: (String) -> (text: String, then: String)
        private var request = ""

        init(pcPort: Int, answer: @escaping (String) -> (text: String, then: String)) { (self.pcPort, self.answer) = (pcPort, answer) }

        func channelRead(context: ChannelHandlerContext, data: NIOAny) {
            var buffer = unwrapInboundIn(data)
            request += buffer.readString(length: buffer.readableBytes) ?? ""
            guard request.contains("\r\n\r\n") else { return }
            let (text, then) = answer(request)
            request = ""
            context.writeAndFlush(wrapOutboundOut(context.channel.allocator.buffer(string: text)), promise: nil)
            guard then != "404" else { return }
            let phone = context.channel
            // the phone sends nothing before "ready": no byte is lost while the PC is connected
            let sync = context.pipeline.syncOperations
            sync.removeHandler(self, promise: nil)
            do {
                try sync.addHandler(WebSocketFrameEncoder())
                try sync.addHandler(ByteToMessageHandler(WebSocketFrameDecoder(maxFrameSize: 1 << 20)))
                if then == "timeout" {
                    var code = phone.allocator.buffer(capacity: 2)
                    code.writeInteger(UInt16(4504))
                    phone.writeAndFlush(WebSocketFrame(fin: true, opcode: .connectionClose, data: code), promise: nil)
                    return
                }
                let toPC = ToPC()
                try sync.addHandler(toPC)
                ClientBootstrap(group: phone.eventLoop)
                    .channelInitializer { pc in pc.eventLoop.makeCompletedFuture { try pc.pipeline.syncOperations.addHandler(ToPhone(phone)) } }
                    .connect(host: "127.0.0.1", port: pcPort)
                    .assumeIsolated()
                    .whenSuccess { pc in
                        toPC.pc = pc
                        phone.writeAndFlush(WebSocketFrame(fin: true, opcode: .text, data: phone.allocator.buffer(string: #"{"type":"ready"}"#)), promise: nil)
                    }
            } catch {
                phone.close(promise: nil)
            }
        }
    }

    private final class ToPC: ChannelInboundHandler, @unchecked Sendable {
        typealias InboundIn = WebSocketFrame
        var pc: Channel?
        func channelRead(context: ChannelHandlerContext, data: NIOAny) {
            let frame = unwrapInboundIn(data)
            if frame.opcode == .binary { pc?.writeAndFlush(frame.unmaskedData, promise: nil) }
        }
        func channelInactive(context: ChannelHandlerContext) { pc?.close(promise: nil) }
    }

    private final class ToPhone: ChannelInboundHandler, @unchecked Sendable {
        typealias InboundIn = ByteBuffer
        private let phone: Channel
        init(_ phone: Channel) { self.phone = phone }
        func channelRead(context: ChannelHandlerContext, data: NIOAny) {
            phone.writeAndFlush(WebSocketFrame(fin: true, opcode: .binary, data: unwrapInboundIn(data)), promise: nil)
        }
        func channelInactive(context: ChannelHandlerContext) { phone.close(promise: nil) }
    }
}
