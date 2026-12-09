import CryptoKit
import Foundation
import NIOCore
import NIOPosix
import Testing
@testable import StarkLink

/// The relay may send "ready" in the same packet as its answer to the upgrade (a PC that opens its stream at once, a
/// phone that reads late): those bytes must reach the phone, or it waits for "ready" until it gives up.
struct RelayReadyTests {
    @Test func readyInTheSamePacketAsTheUpgradeIsSeen() async throws {
        let group = MultiThreadedEventLoopGroup.singleton
        let server = try await ServerBootstrap(group: group)
            .childChannelInitializer { channel in
                channel.eventLoop.makeCompletedFuture { try channel.pipeline.syncOperations.addHandler(EagerRelay()) }
            }
            .bind(host: "127.0.0.1", port: 0)
            .get()
        defer { server.close(promise: nil) }
        let port = try #require(server.localAddress?.port)
        let relay = RelayTransport(url: URL(string: "ws://127.0.0.1:\(port)/v1/phone?id=test")!, plainForTesting: true)
        let started = ContinuousClock.now
        let channel = try await relay.connect(group: group, timeout: .seconds(5))
        try await channel.close()
        #expect(ContinuousClock.now - started < .seconds(5))
    }
}

/// A relay that answers the upgrade and sends "ready" in one write
private final class EagerRelay: ChannelInboundHandler, @unchecked Sendable {
    typealias InboundIn = ByteBuffer
    typealias OutboundOut = ByteBuffer
    private var request = ""

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        var buffer = unwrapInboundIn(data)
        request += buffer.readString(length: buffer.readableBytes) ?? ""
        guard request.contains("\r\n\r\n") else { return }
        let key = request.split(separator: "\r\n").first { $0.lowercased().hasPrefix("sec-websocket-key:") }
            .map { $0.split(separator: ":", maxSplits: 1)[1].trimmingCharacters(in: .whitespaces) } ?? ""
        let accept = Data(Insecure.SHA1.hash(data: Data((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").utf8))).base64EncodedString()
        let ready = Array(#"{"type":"ready"}"#.utf8)
        var out = context.channel.allocator.buffer(capacity: 256)
        out.writeString("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        + "Sec-WebSocket-Accept: \(accept)\r\n\r\n")
        out.writeBytes([0x81, UInt8(ready.count)] + ready)     // one unmasked text frame
        context.writeAndFlush(wrapOutboundOut(out), promise: nil)
        request = ""
    }
}
