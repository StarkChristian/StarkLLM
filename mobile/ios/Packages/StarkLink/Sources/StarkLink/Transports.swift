import Darwin
import Foundation
import NIOCore
import NIOHTTP1
import NIOPosix
import NIOWebSocket
import NIOSSL
import StarkCore

/// How a connection to the PC is opened before the pinned TLS: the plain bytes underneath.
/// Each way returns an active channel whose pipeline passes the PC's bytes (TCP, or the relay's WebSocket frames).
protocol Transport: Sendable {
    func connect(group: EventLoopGroup, timeout: TimeAmount) async throws -> Channel
}

extension ClientBootstrap {
    /// A PC that lost its power, or a network that is gone, closes nothing: the system asks the other end after 10 s of
    /// silence, then every 5 s, and ends the connection after four questions without an answer. A model that thinks for
    /// minutes is not affected, since the other end's system answers and not the model.
    func noticingDeadPeers() -> ClientBootstrap {
        channelOption(.socketOption(.so_keepalive), value: 1)
            .channelOption(.tcpOption(.init(rawValue: TCP_KEEPALIVE)), value: 10)
            .channelOption(.tcpOption(.init(rawValue: TCP_KEEPINTVL)), value: 5)
            .channelOption(.tcpOption(.init(rawValue: TCP_KEEPCNT)), value: 4)
    }
}

/// The home network: TCP to one of the PC's addresses
struct HomeTransport: Transport {
    let host: String
    let port: Int

    func connect(group: EventLoopGroup, timeout: TimeAmount) async throws -> Channel {
        try await ClientBootstrap(group: group)
            .connectTimeout(timeout)
            .channelOption(.socketOption(.tcp_nodelay), value: 1)
            .noticingDeadPeers()
            .connect(host: host, port: port)
            .get()
    }
}

/// A key from the PC's offer: valid for this phone only, until `expiresAt`
public struct DirectKey: Sendable {
    public let id: [UInt8]
    public let secret: [UInt8]
    public let expiresAt: Date

    public init(id: [UInt8], secret: [UInt8], expiresAt: Date) {
        self.id = id
        self.secret = secret
        self.expiresAt = expiresAt
    }
}

/// The direct way (option 15): TCP to the PC's router port, the 68-byte preamble, the PC's one byte; then the pinned TLS.
/// (The IPv6 way with simultaneous open comes in a later step; the router port is the same preamble on another socket.)
struct DirectTransport: Transport {
    let host: String
    let port: Int
    let key: DirectKey

    func connect(group: EventLoopGroup, timeout: TimeAmount) async throws -> Channel {
        guard key.expiresAt > Date() else { throw LinkError.directRefused("The key for the direct connection has expired") }
        let channel = try await ClientBootstrap(group: group)
            .connectTimeout(min(timeout, .milliseconds(2_500)))
            .channelOption(.socketOption(.tcp_nodelay), value: 1)
            .noticingDeadPeers()
            .connect(host: host, port: port)
            .get()
        let ack = channel.eventLoop.makePromise(of: Void.self)
        let preamble = Direct.preamble(keyID: key.id, key: key.secret)
        do {
            try await channel.pipeline.addHandler(PreambleHandler(preamble: preamble, done: ack), name: PreambleHandler.name).get()
            // the PC answers within a few seconds or not at all (a wrong key gets no byte back)
            let timer = channel.eventLoop.scheduleTask(in: .seconds(4)) { ack.fail(LinkError.directRefused("no answer")) }
            try await ack.futureResult.get()
            timer.cancel()
            try await channel.pipeline.removeHandler(name: PreambleHandler.name).get()
        } catch {
            channel.close(promise: nil)
            throw error
        }
        return channel
    }
}

/// Sends the preamble and waits for the PC's single byte 0x01; nothing of TLS is read before.
final class PreambleHandler: ChannelInboundHandler, RemovableChannelHandler, @unchecked Sendable {
    static let name = "starkllm.preamble"
    typealias InboundIn = ByteBuffer
    typealias OutboundOut = ByteBuffer

    private let preamble: [UInt8]
    private let done: EventLoopPromise<Void>

    init(preamble: [UInt8], done: EventLoopPromise<Void>) {
        self.preamble = preamble
        self.done = done
    }

    func handlerAdded(context: ChannelHandlerContext) {
        if context.channel.isActive { send(context) }
    }

    func channelActive(context: ChannelHandlerContext) {
        send(context)
        context.fireChannelActive()
    }

    private func send(_ context: ChannelHandlerContext) {
        context.writeAndFlush(wrapOutboundOut(context.channel.allocator.buffer(bytes: preamble)), promise: nil)
    }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        var buffer = unwrapInboundIn(data)
        if buffer.readInteger(as: UInt8.self) == Direct.ack, buffer.readableBytes == 0 {
            done.succeed()
        } else {
            done.fail(LinkError.directRefused("The PC did not accept the direct connection"))
            context.close(promise: nil)
        }
    }

    func channelInactive(context: ChannelHandlerContext) {
        done.fail(LinkError.directRefused("closed"))
        context.fireChannelInactive()
    }
}

/// Away from home through the StarkLLM relay: a WebSocket to `<relay>/v1/phone?id=<id>` with the relay's own (public)
/// certificate; after the relay's text `{"type":"ready"}`, binary frames carry the bytes of the pinned TLS to the PC.
/// The relay sees encrypted bytes only.
struct RelayTransport: Transport {
    let url: URL
    /// tests only: a relay on this machine without TLS (relay/server.js as in its own tests); the app needs wss://
    var plainForTesting = false

    func connect(group: EventLoopGroup, timeout: TimeAmount) async throws -> Channel {
        let plain = plainForTesting && url.scheme == "ws"
        guard url.scheme == "wss" || plain, let host = url.host else { throw LinkError.relayRefused("bad address") }
        let port = url.port ?? (plain ? 80 : 443)
        let path = (url.path.isEmpty ? "/" : url.path) + (url.query.map { "?" + $0 } ?? "")
        let ready = group.next().makePromise(of: Void.self)
        let upgraded = group.next().makePromise(of: Void.self)
        let tls = try NIOSSLContext(configuration: .makeClientConfiguration())   // the relay's public certificate, full check
        let channel = try await ClientBootstrap(group: group)
            .connectTimeout(timeout)
            .noticingDeadPeers()
            .channelInitializer { channel in
                channel.eventLoop.makeCompletedFuture {
                    if !plain {
                        try channel.pipeline.syncOperations.addHandler(NIOSSLClientHandler(context: tls, serverHostname: host))
                    }
                    let upgrader = NIOWebSocketClientUpgrader(
                        maxFrameSize: 1 << 20,
                        automaticErrorHandling: true,
                        upgradePipelineHandler: { channel, _ in
                            channel.eventLoop.makeCompletedFuture {
                                // the HTTP part is over: from here on the bytes are WebSocket frames
                                channel.pipeline.syncOperations.removeHandler(name: UpgradeRequest.name, promise: nil)
                                try channel.pipeline.syncOperations.addHandler(RelayBridge(ready: ready), name: RelayBridge.name)
                                upgraded.succeed()
                            }
                        }
                    )
                    let config: NIOHTTPClientUpgradeSendableConfiguration = (
                        upgraders: [upgrader],
                        completionHandler: { _ in }
                    )
                    // "ready" can come in the same packet as the answer to the upgrade: those bytes go on to the
                    // WebSocket handlers (by default the HTTP decoder drops them, and the phone waits for "ready" in vain)
                    try channel.pipeline.syncOperations.addHTTPClientHandlers(leftOverBytesStrategy: .forwardBytes,
                                                                              withClientUpgrade: config)
                    try channel.pipeline.syncOperations.addHandler(UpgradeRequest(host: host, path: path, failed: upgraded),
                                                                   name: UpgradeRequest.name)
                }
            }
            .connect(host: host, port: port)
            .get()
        do {
            let timer = channel.eventLoop.scheduleTask(in: .seconds(20)) {
                ready.fail(LinkError.relayRefused("The relay did not connect the PC in time"))
            }
            try await upgraded.futureResult.get()
            try await ready.futureResult.get()
            timer.cancel()
        } catch {
            channel.close(promise: nil)
            throw error
        }
        return channel
    }
}

/// The relay and the ids the PC is known by there (`RelayIDs`).
struct RelayRoute {
    let base: String
    var ids: RelayIDs
    /// tests only: see `RelayTransport`
    var plainForTesting = false
}

/// One way through the relay: the id the PC named last, and only when the relay knows no PC with it (404) the earlier
/// one, once. `used` is the id the connection was made with.
final class RelayTry: Transport, @unchecked Sendable {
    private let route: RelayRoute
    private let lock = NSLock()
    private var _used: String?
    var used: String? { lock.withLock { _used } }

    init(_ route: RelayRoute) { self.route = route }

    func connect(group: EventLoopGroup, timeout: TimeAmount) async throws -> Channel {
        for id in [route.ids.current, route.ids.earlier].compactMap({ $0 }) {
            guard let url = Relay.phoneURL(relayURL: route.base, id: id) else { continue }
            do {
                let channel = try await RelayTransport(url: url, plainForTesting: route.plainForTesting).connect(group: group, timeout: timeout)
                lock.withLock { _used = id }
                return channel
            } catch LinkError.relayUnknownPC {
                try Task.checkCancellation()
            }
        }
        throw LinkError.relayUnknownPC
    }
}

/// Sends the HTTP request that asks the relay for the WebSocket; an answer without the upgrade (the PC is unknown or
/// offline: the relay answers with a status) fails the connection.
final class UpgradeRequest: ChannelInboundHandler, RemovableChannelHandler, @unchecked Sendable {
    static let name = "starkllm.upgrade"
    typealias InboundIn = HTTPClientResponsePart
    typealias OutboundOut = HTTPClientRequestPart

    private let host: String
    private let path: String
    private let failed: EventLoopPromise<Void>

    init(host: String, path: String, failed: EventLoopPromise<Void>) {
        self.host = host
        self.path = path
        self.failed = failed
    }

    func channelActive(context: ChannelHandlerContext) {
        var head = HTTPRequestHead(version: .http1_1, method: .GET, uri: path)
        head.headers.add(name: "Host", value: host)
        context.write(wrapOutboundOut(.head(head)), promise: nil)
        context.writeAndFlush(wrapOutboundOut(.end(nil)), promise: nil)
        context.fireChannelActive()
    }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        if case .head(let head) = unwrapInboundIn(data) {
            failed.fail(head.status == .notFound ? LinkError.relayUnknownPC : .relayRefused("relay \(head.status.code)"))
            context.close(promise: nil)
        }
    }

    func errorCaught(context: ChannelHandlerContext, error: Error) {
        failed.fail(error)
        context.close(promise: nil)
    }

    func channelInactive(context: ChannelHandlerContext) {
        failed.fail(LinkError.relayRefused("closed"))
        context.fireChannelInactive()
    }
}

/// Between the relay's WebSocket frames and the pinned TLS above: binary frames in are bytes up, bytes down are binary
/// frames out (masked, as a client must; at most 1 MB each, the relay's limit). Pings are answered and sent every 20 s.
final class RelayBridge: ChannelDuplexHandler, @unchecked Sendable {
    static let name = "starkllm.relay"
    typealias InboundIn = WebSocketFrame
    typealias InboundOut = ByteBuffer
    typealias OutboundIn = ByteBuffer
    typealias OutboundOut = WebSocketFrame

    private let ready: EventLoopPromise<Void>
    private var isReady = false
    private var pinger: RepeatedTask?
    static let maxFrame = 1 << 20

    init(ready: EventLoopPromise<Void>) { self.ready = ready }

    func handlerAdded(context: ChannelHandlerContext) {
        let loopBound = NIOLoopBound(context, eventLoop: context.eventLoop)
        pinger = context.eventLoop.scheduleRepeatedTask(initialDelay: .seconds(20), delay: .seconds(20)) { [weak self] _ in
            guard let self else { return }
            let ctx = loopBound.value
            ctx.writeAndFlush(self.wrapOutboundOut(WebSocketFrame(fin: true, opcode: .ping, maskKey: .random(),
                                                                  data: ctx.channel.allocator.buffer(capacity: 0))), promise: nil)
        }
    }

    func handlerRemoved(context: ChannelHandlerContext) { pinger?.cancel() }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        let frame = unwrapInboundIn(data)
        switch frame.opcode {
        case .text:
            var d = frame.unmaskedData
            if !isReady, let s = d.readString(length: d.readableBytes), s.contains("\"ready\"") {
                isReady = true
                ready.succeed()
            }
        case .binary, .continuation:
            if frame.unmaskedData.readableBytes > 0 { context.fireChannelRead(wrapInboundOut(frame.unmaskedData)) }
        case .ping:
            context.writeAndFlush(wrapOutboundOut(WebSocketFrame(fin: true, opcode: .pong, maskKey: .random(),
                                                                 data: frame.unmaskedData)), promise: nil)
        case .connectionClose:
            ready.fail(LinkError.relayRefused("closed"))
            context.close(promise: nil)
        default:
            break
        }
    }

    func write(context: ChannelHandlerContext, data: NIOAny, promise: EventLoopPromise<Void>?) {
        var buffer = unwrapOutboundIn(data)
        while buffer.readableBytes > Self.maxFrame {
            let part = buffer.readSlice(length: Self.maxFrame)!
            context.write(wrapOutboundOut(WebSocketFrame(fin: true, opcode: .binary, maskKey: .random(), data: part)), promise: nil)
        }
        context.write(wrapOutboundOut(WebSocketFrame(fin: true, opcode: .binary, maskKey: .random(), data: buffer)), promise: promise)
    }

    func channelInactive(context: ChannelHandlerContext) {
        ready.fail(LinkError.relayRefused("closed"))
        context.fireChannelInactive()
    }
}
