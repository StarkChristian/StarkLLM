import Foundation
import NIOCore
import StarkCore

/// The reliable stream of the direct UDP way (`UdpStream` in StarkCore) in a NIO pipeline: below it a UDP socket
/// (`AddressedEnvelope<ByteBuffer>`), above it a byte stream (`ByteBuffer`) for the 68-byte preamble and the pinned TLS,
/// as on the other ways. Only packets from the bound address of the PC reach the stream; everything else is dropped
/// without an answer.
///
/// A write completes when its bytes left the stream's queue for the first time, so a file upload waits for the window
/// as it would on TCP. Closing the channel sends this side's end (FIN) first and closes the socket when the PC
/// acknowledged it or after 2 s. When the stream ends (both sides done, a reset, a timeout), the socket closes, and the
/// layers above see the connection end as on TCP.
final class UdpStreamHandler: ChannelDuplexHandler, RemovableChannelHandler, @unchecked Sendable {
    static let name = "starkllm.udp-stream"
    typealias InboundIn = AddressedEnvelope<ByteBuffer>
    typealias InboundOut = ByteBuffer
    typealias OutboundIn = ByteBuffer
    typealias OutboundOut = AddressedEnvelope<ByteBuffer>

    static let closeWait: TimeAmount = .seconds(2)

    private let stream: UdpStream
    private let peer: SocketAddress
    private let now: () -> Int64
    private var writes: [(end: Int, promise: EventLoopPromise<Void>?)] = []
    private var timer: Scheduled<Void>?
    private var closing: EventLoopPromise<Void>?
    private var closeTimer: Scheduled<Void>?
    private var reported = false

    /// the reason the stream ended, when it did not end cleanly (tests, the app's log)
    private(set) var failure: String?

    init(stream: UdpStream, peer: SocketAddress, now: @escaping () -> Int64 = UdpStreamHandler.monotonicMs) {
        self.stream = stream
        self.peer = peer
        self.now = now
    }

    static func monotonicMs() -> Int64 { Int64(NIODeadline.now().uptimeNanoseconds / 1_000_000) }

    func handlerAdded(context: ChannelHandlerContext) {
        schedule(context)
    }

    func handlerRemoved(context: ChannelHandlerContext) {
        timer?.cancel()
        closeTimer?.cancel()
    }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        let envelope = unwrapInboundIn(data)
        guard envelope.remoteAddress == peer else { return }
        stream.receive(Array(buffer: envelope.data), now: now())
        settle(context)
    }

    func write(context: ChannelHandlerContext, data: NIOAny, promise: EventLoopPromise<Void>?) {
        let buffer = unwrapOutboundIn(data)
        guard stream.state == .open, closing == nil else {
            promise?.fail(ChannelError.ioOnClosedChannel)
            return
        }
        stream.write(Array(buffer: buffer), now: now())
        writes.append((stream.written, promise))
        settle(context)
    }

    func flush(context: ChannelHandlerContext) {
        // the packets went out in `settle`
    }

    func close(context: ChannelHandlerContext, mode: CloseMode, promise: EventLoopPromise<Void>?) {
        switch mode {
        case .output:
            stream.finish(now: now())
            settle(context)
            promise?.succeed()
        case .input:
            promise?.fail(ChannelError.operationUnsupported)
        default:
            if stream.state != .open {
                context.close(mode: mode, promise: promise)
                return
            }
            if let closing {
                promise.map { closing.futureResult.cascade(to: $0) }
                return
            }
            let p = context.eventLoop.makePromise(of: Void.self)
            promise.map { p.futureResult.cascade(to: $0) }
            closing = p
            stream.finish(now: now())
            closeTimer = context.eventLoop.scheduleTask(in: Self.closeWait) { [weak self] in
                guard let self else { return }
                self.stream.close(now: self.now())
                self.settle(context)
            }
            settle(context)
        }
    }

    func channelInactive(context: ChannelHandlerContext) {
        timer?.cancel()
        closeTimer?.cancel()
        let closed = ChannelError.ioOnClosedChannel
        for w in writes { w.promise?.fail(closed) }
        writes = []
        context.fireChannelInactive()
    }

    private func schedule(_ context: ChannelHandlerContext) {
        timer?.cancel()
        guard stream.state == .open else { return }
        timer = context.eventLoop.scheduleTask(in: .milliseconds(stream.nextTickMs)) { [weak self] in
            guard let self else { return }
            self.stream.tick(now: self.now())
            self.settle(context)
        }
    }

    /// sends what the stream wants sent, passes up what arrived, completes writes, and closes when the stream ended
    private func settle(_ context: ChannelHandlerContext) {
        // the PC ended its side: this side ends too (HTTP over TLS has nothing to send after that)
        if stream.inputEnded && stream.state == .open { stream.finish(now: now()) }
        let packets = stream.takePackets()
        for p in packets {
            let envelope = AddressedEnvelope(remoteAddress: peer, data: context.channel.allocator.buffer(bytes: p))
            context.write(wrapOutboundOut(envelope), promise: nil)
        }
        if !packets.isEmpty { context.flush() }
        let received = stream.takeReceived()
        for chunk in received { context.fireChannelRead(wrapInboundOut(context.channel.allocator.buffer(bytes: chunk))) }
        if !received.isEmpty { context.fireChannelReadComplete() }
        while let w = writes.first, w.end <= stream.sent {
            writes.removeFirst()
            w.promise?.succeed()
        }
        switch stream.state {
        case .open:
            schedule(context)
        case .finished, .failed:
            if case .failed(let why) = stream.state, failure == nil, why != "closed" { failure = why }
            timer?.cancel()
            closeTimer?.cancel()
            // the last packets (an ACK, a reset) are on their way before the socket closes
            for p in stream.takePackets() {
                context.write(wrapOutboundOut(AddressedEnvelope(remoteAddress: peer, data: context.channel.allocator.buffer(bytes: p))), promise: nil)
            }
            context.flush()
            if !reported {
                reported = true
                let done = closing
                closing = nil
                context.close(promise: done)
            }
        }
    }
}
