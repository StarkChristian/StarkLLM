import Foundation
import NIOCore
import NIOPosix
import StarkCore

/// Where the direct UDP way may go and how it learns this phone's public address (docs/phone-away.md, "Direct over UDP";
/// docs/phone-away-ios.md). The app uses `internet`; tests use a STUN stand-in and the PC on this machine.
public struct UDPConfig: Sendable {
    /// the STUN servers, tried in this order (only the first that resolves to an IPv4 address is asked)
    public var stun: [DirectAddress]
    /// where probes may go, and which own address may be told to the PC
    public var peerAllowed: @Sendable (String) -> Bool
    /// the address the socket binds to
    public var bindHost: String
    /// how long the probes run before the relay stays the way
    public var budget: TimeAmount

    public init(stun: [DirectAddress], peerAllowed: @escaping @Sendable (String) -> Bool, bindHost: String, budget: TimeAmount) {
        self.stun = stun
        self.peerAllowed = peerAllowed
        self.bindHost = bindHost
        self.budget = budget
    }

    /// Cloudflare's public STUN server, a plain binding request with no attribute (as the PC and Android); probes only to
    /// literal public IPv4 addresses with a port from 1024
    public static let internet = UDPConfig(
        stun: UdpWire.stunServers.map { DirectAddress(host: $0.host, port: $0.port) },
        peerAllowed: { Direct.isPublicIPv4(Direct.literal($0)) },
        bindHost: "0.0.0.0", budget: .seconds(6))
}

/// The direct UDP way as a `Transport`: one UDP socket per connection. It asks the STUN server for this phone's public
/// address, tells the PC through the relay (`signal`, inside the pinned TLS), probes the PC's candidates until a packet
/// of the PC arrives, then runs the reliable stream on that path and the same 68-byte preamble as the other direct
/// ways. The channel it returns carries bytes, so the pinned TLS and HTTP go on top as on every way.
struct UDPTransport: Transport {
    let key: DirectKey
    let config: UDPConfig
    /// tells the PC (through the relay) the session, the key id and this phone's candidates; returns the PC's
    let signal: @Sendable (_ session: [UInt8], _ keyID: [UInt8], _ mine: [DirectAddress]) async throws -> [DirectAddress]

    func connect(group: EventLoopGroup, timeout: TimeAmount) async throws -> Channel {
        guard key.expiresAt > Date() else { throw LinkError.directRefused("The key for the direct connection has expired") }
        let endpoint = UdpEndpointHandler(allowed: config.peerAllowed)
        let channel = try await DatagramBootstrap(group: group)
            .channelInitializer { $0.pipeline.addHandler(endpoint, name: UdpEndpointHandler.name) }
            .bind(host: config.bindHost, port: 0)
            .get()
        do {
            guard let server = await Self.firstIPv4(config.stun) else { throw LinkError.directRefused("No STUN server") }
            var mine: DirectAddress?
            for _ in 0..<3 where mine == nil {
                mine = try await endpoint.reflexive(server: server, wait: .milliseconds(700), on: channel.eventLoop)
            }
            guard let mine, config.peerAllowed(mine.host) else {
                throw LinkError.directRefused("No public address for the UDP way")
            }
            let session = Direct.randomBytes(8)
            let theirs = try await signal(session, key.id, [mine])
                .filter { config.peerAllowed($0.host) && (1024...65535).contains($0.port) }
                .prefix(4)
                .compactMap { try? SocketAddress(ipAddress: $0.host, port: $0.port) }
            guard !theirs.isEmpty else { throw LinkError.directRefused("bad address") }
            _ = try await endpoint.punch(session: session, key: key.secret, candidates: Array(theirs),
                                         budget: min(config.budget, timeout), on: channel.eventLoop)
            // the stream runs; the preamble and the PC's one byte as on the other direct ways
            let ack = channel.eventLoop.makePromise(of: Void.self)
            let preamble = Direct.preamble(keyID: key.id, key: key.secret)
            try await channel.pipeline.addHandler(PreambleHandler(preamble: preamble, done: ack), name: PreambleHandler.name).get()
            let timer = channel.eventLoop.scheduleTask(in: .seconds(4)) { ack.fail(LinkError.directRefused("no answer")) }
            try await ack.futureResult.get()
            timer.cancel()
            try await channel.pipeline.removeHandler(name: PreambleHandler.name).get()
            return try await Self.bytes(over: channel, group: group)
        } catch {
            channel.close(promise: nil)
            throw error
        }
    }

    /// The pinned TLS needs a channel of a byte stream (NIOSSL asks it about half-closure, which a UDP channel does not
    /// know): a pair of connected local sockets, one end joined to the UDP stream, the other returned. No port is opened.
    /// (The PC does the same with a connection to 127.0.0.1, `bridgeUdp` in desktop/phonelink.js.) An end on one side
    /// closes the other.
    static func bytes(over udp: Channel, group: EventLoopGroup) async throws -> Channel {
        var fds: [CInt] = [-1, -1]
        guard socketpair(AF_UNIX, SOCK_STREAM, 0, &fds) == 0 else { throw LinkError.directRefused("socketpair") }
        var on: CInt = 1
        for fd in fds { _ = setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &on, socklen_t(MemoryLayout<CInt>.size)) }
        let inner: Channel
        do {
            inner = try await ClientBootstrap(group: udp.eventLoop)
                .channelOption(.autoRead, value: false)
                .channelInitializer { ch in ch.pipeline.addHandler(Glue(partner: udp, paced: true)) }
                .withConnectedSocket(fds[1]).get()
        } catch {
            close(fds[0])
            close(fds[1])
            throw error
        }
        do {
            try await udp.pipeline.addHandler(Glue(partner: inner, paced: false)).get()
            return try await ClientBootstrap(group: group).withConnectedSocket(fds[0]).get()
        } catch {
            inner.close(promise: nil)
            throw error
        }
    }

    /// the first server that has an IPv4 address (the socket is IPv4; on a network with IPv6 only there is none, and the
    /// relay stays the way)
    static func firstIPv4(_ servers: [DirectAddress]) async -> SocketAddress? {
        await Task.detached {
            for s in servers {
                if let a = resolveIPv4(s.host, port: s.port) { return a }
            }
            return nil
        }.value
    }

    static func resolveIPv4(_ host: String, port: Int) -> SocketAddress? {
        var hints = addrinfo()
        hints.ai_family = AF_INET
        hints.ai_socktype = SOCK_DGRAM
        var result: UnsafeMutablePointer<addrinfo>?
        guard getaddrinfo(host, String(port), &hints, &result) == 0, let first = result else { return nil }
        defer { freeaddrinfo(result) }
        guard let sa = first.pointee.ai_addr, first.pointee.ai_family == AF_INET else { return nil }
        let v4 = sa.withMemoryRebound(to: sockaddr_in.self, capacity: 1) { $0.pointee }
        return SocketAddress(v4, host: host)
    }
}

/// The phone's end of the UDP way before the stream: the STUN answer (only from the server asked, only for our
/// transaction), the probes and their answers (tagged with the offer's key, from the PC's role, from a candidate's
/// address). The first address a valid packet of the PC comes from is kept; the stream (`UdpStreamHandler`) then goes
/// in after this handler, and this one passes on only that address's packets of the session. Everything else is
/// dropped without an answer.
final class UdpEndpointHandler: ChannelDuplexHandler, @unchecked Sendable {
    static let name = "starkllm.udp-endpoint"
    typealias InboundIn = AddressedEnvelope<ByteBuffer>
    typealias InboundOut = AddressedEnvelope<ByteBuffer>
    typealias OutboundIn = AddressedEnvelope<ByteBuffer>
    typealias OutboundOut = AddressedEnvelope<ByteBuffer>

    private struct StunWait {
        let server: SocketAddress
        let tid: [UInt8]
        let answer: EventLoopPromise<DirectAddress?>
    }

    private struct Punch {
        let session: [UInt8]
        let key: [UInt8]
        let sessionKey: [UInt8]
        let candidates: [SocketAddress]
        let found: EventLoopPromise<SocketAddress>
        var peer: SocketAddress?
        var probes: RepeatedTask?
        var deadline: Scheduled<Void>?
    }

    private let allowed: @Sendable (String) -> Bool
    private var context: ChannelHandlerContext?
    private var stunWait: StunWait?
    private var punchState: Punch?

    init(allowed: @escaping @Sendable (String) -> Bool) {
        self.allowed = allowed
    }

    func handlerAdded(context: ChannelHandlerContext) { self.context = context }

    func handlerRemoved(context: ChannelHandlerContext) {
        stopProbes()
        self.context = nil
    }

    func channelInactive(context: ChannelHandlerContext) {
        stunWait?.answer.succeed(nil)
        stunWait = nil
        if let p = punchState, p.peer == nil { p.found.fail(LinkError.closed) }
        stopProbes()
        context.fireChannelInactive()
    }

    // MARK: STUN

    /// this phone's address and port as `server` sees them, or nil after `wait`
    func reflexive(server: SocketAddress, wait: TimeAmount, on loop: EventLoop) async throws -> DirectAddress? {
        try await loop.flatSubmit { [self] in
            let promise = loop.makePromise(of: DirectAddress?.self)
            let tid = Direct.randomBytes(12)
            stunWait = StunWait(server: server, tid: tid, answer: promise)
            send(UdpWire.stunRequest(tid: tid), to: server)
            let timer = loop.scheduleTask(in: wait) { [self] in
                if stunWait?.tid == tid { stunWait = nil }
                promise.succeed(nil)
            }
            return promise.futureResult.always { _ in timer.cancel() }
        }.get()
    }

    // MARK: punching

    /// probes to the PC's candidates until a valid packet of the PC arrives (every 100 ms in the first second, then every
    /// 250 ms); the PC's address, or an error after `budget`
    func punch(session: [UInt8], key: [UInt8], candidates: [SocketAddress], budget: TimeAmount,
               on loop: EventLoop) async throws -> SocketAddress {
        try await loop.flatSubmit { [self] in
            let found = loop.makePromise(of: SocketAddress.self)
            var p = Punch(session: session, key: key, sessionKey: UdpWire.sessionKey(key, session: session),
                          candidates: candidates, found: found)
            let started = NIODeadline.now()
            p.deadline = loop.scheduleTask(in: budget) { [self] in
                guard punchState?.peer == nil else { return }
                stopProbes()
                found.fail(LinkError.directRefused("No direct UDP path in time"))
            }
            punchState = p
            probe()
            // after the first second the probes slow down
            let fast = loop.scheduleRepeatedTask(initialDelay: .milliseconds(100), delay: .milliseconds(100)) { [self] task in
                guard punchState?.peer == nil else { task.cancel(); return }
                if NIODeadline.now() - started >= .seconds(1) {
                    task.cancel()
                    punchState?.probes = loop.scheduleRepeatedTask(initialDelay: .milliseconds(250), delay: .milliseconds(250)) { [self] _ in
                        probe()
                    }
                    return
                }
                probe()
            }
            punchState?.probes = fast
            return found.futureResult
        }.get()
    }

    private func probe() {
        guard let p = punchState, p.peer == nil else { return }
        let packet = UdpWire.packet(UdpWire.probe, session: p.session, key: p.key,
                                    body: UdpWire.probeBody(role: UdpWire.rolePhone, nonce: Direct.randomBytes(8)))
        for c in p.candidates { send(packet, to: c) }
    }

    private func stopProbes() {
        punchState?.probes?.cancel()
        punchState?.probes = nil
        punchState?.deadline?.cancel()
        punchState?.deadline = nil
    }

    // the first address heard from is kept: one of the PC's candidates, or the same address with another port
    private func bindable(_ p: Punch, _ from: SocketAddress) -> Bool {
        if let peer = p.peer { return peer == from }
        guard let ip = from.ipAddress, allowed(ip) else { return false }
        return p.candidates.contains { $0.ipAddress == ip }
    }

    private func establish(_ from: SocketAddress, context: ChannelHandlerContext) {
        guard var p = punchState, p.peer == nil else { return }
        p.peer = from
        punchState = p
        stopProbes()
        let stream = UdpStream(session: p.session, key: p.key, now: UdpStreamHandler.monotonicMs())
        do {
            try context.pipeline.syncOperations.addHandler(UdpStreamHandler(stream: stream, peer: from), name: UdpStreamHandler.name,
                                                           position: .after(self))
            p.found.succeed(from)
        } catch {
            p.found.fail(error)
        }
    }

    // MARK: packets

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        let envelope = unwrapInboundIn(data)
        let from = envelope.remoteAddress
        let bytes = Array(buffer: envelope.data)
        if UdpWire.isStun(bytes) {
            // only the answer to our transaction, and only from the server it was sent to
            if let w = stunWait, w.server == from, let a = UdpWire.stunParse(bytes, tid: w.tid) {
                stunWait = nil
                w.answer.succeed(a)
            }
            return
        }
        guard let type = UdpWire.type(bytes), let p = punchState, UdpWire.session(bytes) == p.session else { return }
        if type == UdpWire.probe || type == UdpWire.probeAck {
            guard let body = UdpWire.open(bytes, key: p.key), body.count == 9, body[0] == UdpWire.rolePC,
                  bindable(p, from) else { return }
            if type == UdpWire.probe {
                let answer = UdpWire.packet(UdpWire.probeAck, session: p.session, key: p.key,
                                            body: UdpWire.probeBody(role: UdpWire.rolePhone, nonce: Direct.randomBytes(8)))
                send(answer, to: from)
            }
            establish(from, context: context)
            return
        }
        if p.peer == nil {
            guard UdpWire.open(bytes, key: p.sessionKey) != nil, bindable(p, from) else { return }
            establish(from, context: context)
        }
        guard punchState?.peer == from else { return }
        context.fireChannelRead(data)
    }

    private func send(_ bytes: [UInt8], to address: SocketAddress) {
        guard let context else { return }
        let envelope = AddressedEnvelope(remoteAddress: address, data: context.channel.allocator.buffer(bytes: bytes))
        context.writeAndFlush(wrapOutboundOut(envelope), promise: nil)
    }
}

/// Passes the bytes of one channel to another and closes it when this one ends. `paced`: the next bytes are read only
/// when the partner took the last ones (into the UDP stream's window), so a large upload does not pile up in memory.
final class Glue: ChannelInboundHandler, @unchecked Sendable {
    typealias InboundIn = ByteBuffer

    private let partner: Channel
    private let paced: Bool

    init(partner: Channel, paced: Bool) {
        self.partner = partner
        self.paced = paced
    }

    func handlerAdded(context: ChannelHandlerContext) {
        if paced && context.channel.isActive { context.read() }
    }

    func channelActive(context: ChannelHandlerContext) {
        if paced { context.read() }
        context.fireChannelActive()
    }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        let buffer = unwrapInboundIn(data)
        let written = partner.writeAndFlush(buffer)
        guard paced else { return }
        let bound = NIOLoopBound(context, eventLoop: context.eventLoop)
        written.hop(to: context.eventLoop).whenComplete { result in
            switch result {
            case .success: bound.value.read()
            case .failure: bound.value.close(promise: nil)
            }
        }
    }

    func channelInactive(context: ChannelHandlerContext) {
        partner.close(promise: nil)
        context.fireChannelInactive()
    }

    func errorCaught(context: ChannelHandlerContext, error: Error) {
        context.close(promise: nil)
    }
}
