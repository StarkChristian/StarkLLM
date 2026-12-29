import CryptoKit
import Foundation
import NIOCore
import NIOHTTP1
import NIOPosix
import NIOSSL
@testable import StarkLink
import StarkCore

/// A stand-in for the PC's phone link (desktop/phonelink.js): TLS with its own certificate, a few answers, and a record
/// of the requests that reached it. With `directKey` it first expects the 68-byte preamble (desktop/phone-direct.js).
final class FakePC: @unchecked Sendable {
    let certificate: TestCertificate
    let channel: Channel
    private let lock = NSLock()
    private var _requests: [HTTPRequestHead] = []
    private var _completed: [String] = []
    private var _closed: [String] = []
    private var held: Channel?

    /// more fields of the hello, e.g. `,"relay_id":"..."`
    private var _helloExtra = ""
    var helloExtra: String {
        get { lock.withLock { _helloExtra } }
        set { lock.withLock { _helloExtra = newValue } }
    }
    /// 200, another status, or nil: hello is not answered
    private var _helloStatus: Int? = 200
    var helloStatus: Int? {
        get { lock.withLock { _helloStatus } }
        set { lock.withLock { _helloStatus = newValue } }
    }

    /// the hello is refused: the PC takes this device on another id at the relay
    private var _wrongDevice = false
    var wrongDevice: Bool {
        get { lock.withLock { _wrongDevice } }
        set { lock.withLock { _wrongDevice = newValue } }
    }

    var port: Int { channel.localAddress!.port! }
    var pin: String { Pin.fingerprint(ofCertificateDER: certificate.der) }
    var requests: [HTTPRequestHead] { lock.withLock { _requests } }
    /// the requests that came to their end, and those whose connection is closed
    var completed: [String] { lock.withLock { _completed } }
    var closed: [String] { lock.withLock { _closed } }
    /// the bodies of the voice requests, by path (small ones only)
    private var _bodies: [String: String] = [:]
    var bodies: [String: String] { lock.withLock { _bodies } }
    func body(_ uri: String, _ text: String) { lock.withLock { _bodies[uri] = text } }

    init(certificate cert: TestCertificate? = nil, directKey: (id: [UInt8], secret: [UInt8])? = nil, group: EventLoopGroup = MultiThreadedEventLoopGroup.singleton) async throws {
        let cert = try cert ?? TestCertificate()
        certificate = cert
        var config = TLSConfiguration.makeServerConfiguration(certificateChain: [.certificate(cert.certificate)],
                                                              privateKey: .privateKey(cert.key))
        config.minimumTLSVersion = .tlsv12
        let context = try NIOSSLContext(configuration: config)
        let box = Box()
        channel = try await ServerBootstrap(group: group)
            .serverChannelOption(.socketOption(.so_reuseaddr), value: 1)
            .childChannelInitializer { child in
                child.eventLoop.makeCompletedFuture {
                    let tlsAndHTTP: () throws -> [ChannelHandler] = {
                        [NIOSSLServerHandler(context: context), ByteToMessageHandler(HTTPRequestDecoder()),
                         HTTPResponseEncoder(), Answer(record: { head in box.pc?.record(head) }, pc: { box.pc })]
                    }
                    if let directKey {
                        try child.pipeline.syncOperations.addHandler(PreambleCheck(key: directKey, next: tlsAndHTTP))
                    } else {
                        try child.pipeline.syncOperations.addHandlers(try tlsAndHTTP())
                    }
                }
            }
            .bind(host: "127.0.0.1", port: 0)
            .get()
        box.pc = self
    }

    func record(_ head: HTTPRequestHead) { lock.withLock { _requests.append(head) } }

    func complete(_ uri: String) { lock.withLock { _completed.append(uri) } }
    func close(_ uri: String) { lock.withLock { _closed.append(uri) } }

    /// An upload into workspace 8: the PC saw the head and reads no more until `readOn()`, so the rest cannot arrive
    func hold(_ channel: Channel) {
        lock.withLock { held = channel }
        channel.setOption(.autoRead, value: false).whenFailure { _ in }
    }

    func readOn() async throws {
        guard let held = lock.withLock({ held }) else { return }
        try await held.setOption(.autoRead, value: true).get()
    }

    func stop() async { try? await channel.close() }

    private final class Box: @unchecked Sendable { weak var pc: FakePC? }
}

/// The PC's gate before TLS: magic, key id, time within two minutes, HMAC; then 0x01 and TLS
final class PreambleCheck: ChannelInboundHandler, RemovableChannelHandler, @unchecked Sendable {
    typealias InboundIn = ByteBuffer
    private let key: (id: [UInt8], secret: [UInt8])
    private let next: () throws -> [ChannelHandler]
    private var buffer = ByteBuffer()

    init(key: (id: [UInt8], secret: [UInt8]), next: @escaping () throws -> [ChannelHandler]) {
        self.key = key
        self.next = next
    }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        var incoming = unwrapInboundIn(data)
        buffer.writeBuffer(&incoming)
        guard buffer.readableBytes >= Direct.preambleSize, let b = buffer.readBytes(length: Direct.preambleSize) else { return }
        let head = Array(b[0..<36])
        let mac = Array(HMAC<SHA256>.authenticationCode(for: head, using: SymmetricKey(data: key.secret)))
        let time = b[12..<20].reduce(Int64(0)) { $0 << 8 | Int64($1) }
        let now = Int64(Date().timeIntervalSince1970 * 1000)
        guard Array(b[0..<4]) == Array("SLD1".utf8), Array(b[4..<12]) == key.id, abs(now - time) < 120_000, Array(b[36..<68]) == mac else {
            context.close(promise: nil)    // nothing back: a scanner sees nothing
            return
        }
        context.writeAndFlush(NIOAny(context.channel.allocator.buffer(bytes: [Direct.ack])), promise: nil)
        do {
            try context.pipeline.syncOperations.addHandlers(try next(), position: .after(self))
            context.pipeline.syncOperations.removeHandler(self, promise: nil)
        } catch {
            context.close(promise: nil)
        }
    }
}

/// The answers of the fake PC
final class Answer: ChannelInboundHandler, @unchecked Sendable {
    typealias InboundIn = HTTPServerRequestPart
    typealias OutboundOut = HTTPServerResponsePart
    private let record: (HTTPRequestHead) -> Void
    private var head: HTTPRequestHead?
    private var received = 0
    private var bytes: [UInt8] = []
    private var refused = false
    private let pc: () -> FakePC?

    init(record: @escaping (HTTPRequestHead) -> Void, pc: @escaping () -> FakePC?) {
        self.record = record
        self.pc = pc
    }

    func channelInactive(context: ChannelHandlerContext) {
        if let head { pc()?.close(head.uri) }
        context.fireChannelInactive()
    }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        switch unwrapInboundIn(data) {
        case .head(let h):
            head = h
            if h.uri == "/api/v1/documents/8/upload" { pc()?.hold(context.channel) }
            record(h)
        case .body(let buffer):
            received += buffer.readableBytes
            if let uri = head?.uri, uri.hasPrefix("/api/v1/voice/") || uri.hasSuffix("/report"), bytes.count < 100_000 { bytes += buffer.readableBytesView }
            if head?.uri == "/api/v1/documents/9/upload", !refused, let head {
                refused = true
                send(context, .payloadTooLarge, #"{"detail":"File too large","reason":"too_large"}"#)
                _ = head
            }
        case .end:
            if let head { pc()?.complete(head.uri) }
            if let head, !bytes.isEmpty { pc()?.body(head.uri, String(decoding: bytes, as: UTF8.self)) }
            guard let head, !refused else { return }
            respond(context, head)
        }
    }

    private func respond(_ context: ChannelHandlerContext, _ head: HTTPRequestHead) {
        switch head.uri {
        case "/phone/v1/hello" where pc()?.wrongDevice == true:
            send(context, .forbidden, #"{"error":"wrong-device"}"#)
        case "/phone/v1/hello":
            guard let status = pc()?.helloStatus else { return }
            guard status == 200 else { return send(context, .init(statusCode: status), #"{"error":"no"}"#) }
            send(context, .ok, #"{"pc_name":"Demo-PC","version":"2.7.0","device_id":"d1","signed_in":true,"level":"work","via":"home"\#(pc()?.helloExtra ?? "")}"#)
        case "/api/v1/chat/sessions/78", "/api/v1/chat/sessions/79":
            // an answer in eight pieces, 150 ms between them; 79 stops after the third
            let body = Array(#"[{"id":42,"title":"Strom","created_at":"2026"}]"#.utf8), size = (body.count + 7) / 8
            var h = HTTPResponseHead(version: .http1_1, status: .ok)
            h.headers.add(name: "Content-Length", value: String(body.count))
            context.write(wrapOutboundOut(.head(h)), promise: nil)
            let bound = NIOLoopBound(context, eventLoop: context.eventLoop)
            for n in 0..<(head.uri.hasSuffix("9") ? 3 : 8) {
                context.eventLoop.scheduleTask(in: .milliseconds(150 * Int64(n))) { [self] in
                    let c = bound.value
                    c.writeAndFlush(wrapOutboundOut(.body(.byteBuffer(c.channel.allocator.buffer(bytes: body[min(n * size, body.count)..<min((n + 1) * size, body.count)])))), promise: nil)
                    if n == 7 { c.writeAndFlush(wrapOutboundOut(.end(nil)), promise: nil) }
                }
            }
        case "/api/v1/chat/sessions/77":
            break       // a PC that takes the request and does not answer
        case "/phone/v1/forget-me":
            send(context, .forbidden, #"{"error":"not-paired"}"#)
        case "/api/v1/dashboard/inbox/count":
            send(context, .ok, #"{"new_count":3}"#)
        case "/api/v1/brief/ahead":
            // an older PC does not have this for phones
            if head.headers.first(name: deviceHeader) == "OLDER" { return send(context, .notFound, #"{"error":"not-available-on-phone"}"#) }
            send(context, .ok, #"{"deadlines":[{"key":"a","date":"2027-01-21","done":false,"remind_on":["2027-01-18"]}],"hints":[]}"#)
        case "/api/v1/dashboard/home":
            send(context, .ok, #"{"today":"t","recent":[{"id":7,"filename":"m.pdf","suspicious":true,"asked_amount":"148.90 GBP"}],"dates":[]}"#)
        case "/api/v1/chat/message/7/report":
            send(context, .ok, head.method == .PUT ? #"{"report":{"reason":"wrong","note":null,"at":"t"}}"# : #"{"report":null}"#)
        case "/api/v1/chat/message/8/report":       // a PC before 2.9: the phone link does not know the route
            send(context, .notFound, #"{"error":"not-available-on-phone"}"#)
        case "/api/v1/chat/message/9/report":       // an engine that does not
            send(context, .methodNotAllowed, #"{"detail":"Method Not Allowed"}"#)
        case "/api/v1/chat/message/10/report":
            send(context, .notFound, #"{"detail":"Message not found"}"#)
        case "/api/v1/chat/message/11/report":
            send(context, .forbidden, #"{"error":"not-allowed"}"#)
        case "/api/v1/chat/stop":
            send(context, .ok, #"{"stopped":true,"message_id":41,"generating":false,"answer_status":"stopped"}"#)
        case "/phone/v1/status":
            send(context, .ok, #"{"version":"2.7.0","level":"manage","actions":["backup-now"]}"#)
        case "/api/v1/dashboard/system-status":
            send(context, .ok, #"{"text_model":{"name":"qwen3:8b","status":"online"}}"#)
        case "/phone/v1/actions/backup-now":
            send(context, .ok, #"{"ok":true,"action":"backup-now"}"#)
        case "/api/v1/voice/transcribe":
            send(context, .ok, #"{"text":" \#(received) "}"#)
        case "/api/v1/voice/again" where String(decoding: bytes, as: UTF8.self).contains("old"):
            send(context, .init(statusCode: 410), #"{"detail":"gone"}"#)
        case "/api/v1/voice/again":
            send(context, .ok, #"{"text":" wie viel ","language":"de","id":"r1","uncertain":false,"outside":false,"alternatives":[],"empty":false,"hold_seconds":120,"model":"small"}"#)
        case "/api/v1/voice/done":
            send(context, .ok, #"{"propose":null}"#)
        case "/api/v1/documents/1/upload":
            send(context, .ok, #"{"id":7,"filename":"\#(received)","status":"extracting"}"#)
        case "/api/v1/documents/1/documents/7/status":
            send(context, .ok, #"{"id":7,"status":"indexed","error_message":null}"#)
        case "/api/v1/chat/sessions/1":
            send(context, .ok, #"[{"id":42,"title":"Strom","created_at":"2026-11-29T10:00:00"}]"#)
        case "/api/v1/chat/session/42":
            send(context, .ok, #"{"chat_id":42,"title":"Strom","messages":[{"role":"user","content":"Hallo"}]}"#)
        case "/api/v1/chat/" where head.headers.contains(name: "X-Test-Drop"):
            context.close(promise: nil)    // the request arrived, then the connection broke
        case "/api/v1/chat/" where head.headers.contains(name: "X-Test-Hang"):
            break
        case "/api/v1/chat/":
            // the answer streams in, a character split between two pieces ("ü" is 0xC3 0xBC)
            var h = HTTPResponseHead(version: .http1_1, status: .ok)
            h.headers.add(name: "X-Chat-ID", value: "42")
            h.headers.add(name: "Transfer-Encoding", value: "chunked")
            context.write(wrapOutboundOut(.head(h)), promise: nil)
            // it begins to answer, then its network is gone: nothing more comes and nothing is closed
            if head.headers.contains(name: "X-Test-Half") {
                return context.writeAndFlush(wrapOutboundOut(.body(.byteBuffer(context.channel.allocator.buffer(string: "Half")))), promise: nil)
            }
            for piece: [UInt8] in [Array("Gr".utf8) + [0xC3], [0xBC] + Array("ße aus ".utf8), Array("Köln".utf8)] {
                context.writeAndFlush(wrapOutboundOut(.body(.byteBuffer(context.channel.allocator.buffer(bytes: piece)))), promise: nil)
            }
            context.writeAndFlush(wrapOutboundOut(.end(nil)), promise: nil)
        default:
            send(context, .notFound, #"{"error":"not-found"}"#)
        }
    }

    private func send(_ context: ChannelHandlerContext, _ status: HTTPResponseStatus, _ json: String) {
        var h = HTTPResponseHead(version: .http1_1, status: status)
        h.headers.add(name: "Content-Type", value: "application/json")
        h.headers.add(name: "Content-Length", value: String(json.utf8.count))
        context.write(wrapOutboundOut(.head(h)), promise: nil)
        context.write(wrapOutboundOut(.body(.byteBuffer(context.channel.allocator.buffer(string: json)))), promise: nil)
        context.writeAndFlush(wrapOutboundOut(.end(nil)), promise: nil)
    }
}
