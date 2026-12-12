import Foundation
import NIOConcurrencyHelpers
import NIOCore
import NIOPosix
import Testing
@testable import StarkLink
import StarkCore

/// The direct UDP way's stream as a NIO handler (UdpStreamHandler) between two real UDP sockets on this machine:
/// bytes both ways in order, write completion, closing with FIN on both sides, and packets from elsewhere dropped.
struct UdpStreamHandlerTests {
    static let key = [UInt8](repeating: 7, count: 32)
    static let session: [UInt8] = [1, 2, 3, 4, 5, 6, 7, 8]

    /// collects what arrives above the stream and notes when the channel ends
    final class Collect: ChannelInboundHandler, @unchecked Sendable {
        typealias InboundIn = ByteBuffer
        let lock = NIOLock()
        private var bytes: [UInt8] = []
        let ended: EventLoopPromise<Void>
        init(ended: EventLoopPromise<Void>) { self.ended = ended }
        func channelRead(context: ChannelHandlerContext, data: NIOAny) {
            let b = unwrapInboundIn(data)
            lock.withLock { bytes += Array(buffer: b) }
        }
        func channelInactive(context: ChannelHandlerContext) {
            ended.succeed()
            context.fireChannelInactive()
        }
        var got: [UInt8] { lock.withLock { bytes } }
    }

    static func socket(_ group: EventLoopGroup) async throws -> Channel {
        try await DatagramBootstrap(group: group).bind(host: "127.0.0.1", port: 0).get()
    }

    static func wire(_ channel: Channel, to peer: SocketAddress) async throws -> (UdpStreamHandler, Collect) {
        let stream = UdpStream(session: session, key: key, now: UdpStreamHandler.monotonicMs())
        let handler = UdpStreamHandler(stream: stream, peer: peer)
        let collect = Collect(ended: channel.eventLoop.makePromise())
        try await channel.pipeline.addHandlers([handler, collect]).get()
        return (handler, collect)
    }

    static func waitFor(_ seconds: Double, _ done: () -> Bool) async throws {
        let end = Date().addingTimeInterval(seconds)
        while !done() && Date() < end { try await Task.sleep(for: .milliseconds(20)) }
    }

    @Test func bytesGoBothWaysInOrderAndClosingEndsBothSides() async throws {
        let group = MultiThreadedEventLoopGroup.singleton
        let a = try await Self.socket(group)
        let b = try await Self.socket(group)
        let (_, gotA) = try await Self.wire(a, to: b.localAddress!)
        let (_, gotB) = try await Self.wire(b, to: a.localAddress!)

        let one = (0..<(200 * 1024)).map { UInt8(truncatingIfNeeded: $0 &* 31) }
        let two = Array("hello from the PC".utf8)
        // a write completes when its bytes went out, not before
        try await a.writeAndFlush(a.allocator.buffer(bytes: one)).get()
        try await b.writeAndFlush(b.allocator.buffer(bytes: two)).get()
        try await Self.waitFor(10) { gotB.got.count >= one.count && gotA.got.count >= two.count }
        #expect(gotB.got == one)
        #expect(gotA.got == two)

        // closing one side sends its FIN; the other ends its side too, and both sockets close
        try await a.close().get()
        try await gotB.ended.futureResult.get()
        try await gotA.ended.futureResult.get()
        #expect(!a.isActive && !b.isActive)
    }

    @Test func packetsFromAnotherAddressNeverReachTheStream() async throws {
        let group = MultiThreadedEventLoopGroup.singleton
        let a = try await Self.socket(group)
        let b = try await Self.socket(group)
        let stranger = try await Self.socket(group)
        let (_, gotA) = try await Self.wire(a, to: b.localAddress!)
        // the right session and key, but from a third socket: dropped
        let skey = UdpWire.sessionKey(Self.key, session: Self.session)
        let p = UdpWire.packet(UdpWire.data, session: Self.session, key: skey, body: UdpWire.dataBody(seq: 0, ack: 0, payload: [42], fin: false))
        try await stranger.writeAndFlush(AddressedEnvelope(remoteAddress: a.localAddress!, data: stranger.allocator.buffer(bytes: p))).get()
        try await Task.sleep(for: .milliseconds(200))
        #expect(gotA.got.isEmpty)
        // the same packet from the bound address arrives
        try await b.writeAndFlush(AddressedEnvelope(remoteAddress: a.localAddress!, data: b.allocator.buffer(bytes: p))).get()
        try await Self.waitFor(3) { !gotA.got.isEmpty }
        #expect(gotA.got == [42])
        try await a.close().get()
        try await stranger.close().get()
        try await b.close().get()
    }

    @Test func aResetFromThePCClosesTheChannel() async throws {
        let group = MultiThreadedEventLoopGroup.singleton
        let a = try await Self.socket(group)
        let b = try await Self.socket(group)
        let (handler, gotA) = try await Self.wire(a, to: b.localAddress!)
        let skey = UdpWire.sessionKey(Self.key, session: Self.session)
        let rst = UdpWire.packet(UdpWire.rst, session: Self.session, key: skey)
        try await b.writeAndFlush(AddressedEnvelope(remoteAddress: a.localAddress!, data: b.allocator.buffer(bytes: rst))).get()
        try await gotA.ended.futureResult.get()
        #expect(handler.failure == "closed by the PC")
        try await b.close().get()
    }
}
