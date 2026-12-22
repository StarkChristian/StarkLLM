import Foundation

/// One reliable, ordered byte stream over a UDP path that is bound to one address of the PC (docs/phone-away.md,
/// "Direct over UDP"): the same protocol and timings as `UdpStream` in Android's `Udp.kt` and `desktop/udp-direct.js`.
/// Retransmission after a timeout (RFC 6298) and when three later packets were acknowledged selectively; a window that
/// grows like TCP's and halves on loss. Ends by itself after `idleMs` without data; a packet goes out at the latest every
/// 15 s (the routers' mappings), and a path that is silent for 45 s is gone.
///
/// It does no I/O and reads no clock: the caller gives the time with every call, sends what `takePackets()` returns and
/// reads what `takeReceived()` returns (the NIO handler `UdpStreamHandler` in StarkLink; tests run it on a virtual
/// clock). Not thread-safe: one owner (an event loop) calls it.
public final class UdpStream {
    public enum State: Equatable, Sendable {
        case open
        /// both sides ended and ours was acknowledged
        case finished
        /// ended by a reset, a timeout or `close()`; the reason, if any
        case failed(String)
    }

    private struct Out {
        let seq: Int64
        let payload: [UInt8]
        let fin: Bool
        var sentAt: Int64 = 0
        var tries = 0
        var again = false
    }

    public static let keepAliveMs: Int64 = 15_000
    public static let silentMs: Int64 = 45_000
    static let maxTries = 9
    static let window: Int64 = 1024

    let session: [UInt8]
    public let sessionKey: [UInt8]
    private let idleMs: Int64

    private var queue: [Out] = []
    private var inflight: [Int64: Out] = [:]
    private var nextSeq: Int64 = 0
    private var lastAck: Int64 = 0
    private var cwnd = 16.0
    private var ssthresh = 512.0
    private var srtt = 0.0
    private var rttvar = 0.0
    private var rto = 1000.0
    private var recoveryUntil: Int64 = 0
    public private(set) var expected: Int64 = 0
    private var ooo: [Int64: (payload: [UInt8], fin: Bool)] = [:]
    private var finSeq: Int64 = -1
    private var finAcked = false
    private var peerFinished = false
    private var gotRst = false
    private var lastSent: Int64
    private var lastHeard: Int64
    private var lastData: Int64

    private var packets: [[UInt8]] = []
    private var received: [[UInt8]] = []

    public private(set) var state: State = .open
    /// bytes given to `write`
    public private(set) var written = 0
    /// bytes that left the queue for the first time (a writer waits for these, not for all it wrote)
    public private(set) var sent = 0
    /// bytes waiting for the window
    public private(set) var queued = 0
    /// the other side ended its direction (FIN): no more bytes come
    public var inputEnded: Bool { peerFinished }

    public init(session: [UInt8], key: [UInt8], idleMs: Int64 = 60_000, now: Int64) {
        self.session = session
        sessionKey = UdpWire.sessionKey(key, session: session)
        self.idleMs = idleMs
        lastSent = now
        lastHeard = now
        lastData = now
    }

    /// the packets to put on the wire, in order
    public func takePackets() -> [[UInt8]] {
        defer { packets = [] }
        return packets
    }

    /// the bytes that arrived in order since the last call
    public func takeReceived() -> [[UInt8]] {
        defer { received = [] }
        return received
    }

    /// when `tick` wants to run next, in ms from now
    public var nextTickMs: Int64 { inflight.isEmpty ? 1000 : 50 }

    // MARK: writing

    public func write(_ bytes: [UInt8], now: Int64) {
        guard state == .open, finSeq < 0 else { return }
        var i = 0
        while i < bytes.count {
            let n = min(UdpWire.mss, bytes.count - i)
            queue.append(Out(seq: nextSeq, payload: Array(bytes[i..<(i + n)]), fin: false))
            nextSeq += 1
            queued += n
            written += n
            i += n
        }
        lastData = now
        pump(now)
    }

    /// sends the end of this side (FIN) after what is queued
    public func finish(now: Int64) {
        guard state == .open, finSeq < 0 else { return }
        finSeq = nextSeq
        nextSeq += 1
        queue.append(Out(seq: finSeq, payload: [], fin: true))
        pump(now)
    }

    /// ends at once: a reset when the two sides have not both ended cleanly
    public func close(now: Int64) {
        guard state == .open else { return }
        end(.failed("closed"), rst: !(finAcked && peerFinished), now: now)
    }

    private func out(_ type: UInt8, _ body: [UInt8], now: Int64) {
        lastSent = now
        packets.append(UdpWire.packet(type, session: session, key: sessionKey, body: body))
    }

    private func dataPacket(_ p: Out, now: Int64) {
        out(UdpWire.data, UdpWire.dataBody(seq: UInt32(truncatingIfNeeded: p.seq), ack: UInt32(truncatingIfNeeded: expected),
                                           payload: p.payload, fin: p.fin), now: now)
    }

    private func pump(_ now: Int64) {
        while !queue.isEmpty && inflight.count < Int(cwnd) {
            var p = queue.removeFirst()
            queued -= p.payload.count
            sent += p.payload.count
            p.sentAt = now
            p.tries = 1
            inflight[p.seq] = p
            dataPacket(p, now: now)
        }
    }

    private func resend(_ seq: Int64, now: Int64) {
        guard var p = inflight[seq] else { return }
        p.sentAt = now
        p.tries += 1
        p.again = true
        inflight[seq] = p
        dataPacket(p, now: now)
    }

    // MARK: reading

    /// A packet from the bound address. False when it is not this session's or its tag is wrong (it is then ignored).
    @discardableResult
    public func receive(_ packet: [UInt8], now: Int64) -> Bool {
        guard let type = UdpWire.type(packet), UdpWire.session(packet) == session,
              let body = UdpWire.open(packet, key: sessionKey) else { return false }
        guard state == .open else { return true }
        lastHeard = now
        switch type {
        case UdpWire.rst:
            gotRst = true
            fail("closed by the PC", now: now)
            return true
        case UdpWire.ack where body.count == 8:
            acked(Int64(UdpWire.u32(body, at: 0)), sack: UdpWire.u32(body, at: 4), now: now)
            return true
        case UdpWire.data where body.count >= 9:
            break
        default:
            return true
        }
        let fin = body[0] & 1 == 1
        let seq = Int64(UdpWire.u32(body, at: 1))
        acked(Int64(UdpWire.u32(body, at: 5)), sack: 0, now: now)
        guard state == .open else { return true }
        let payload = Array(body[9...])
        if !payload.isEmpty { lastData = now }
        if seq >= expected && seq < expected + Self.window && ooo[seq] == nil { ooo[seq] = (payload, fin) }
        while let p = ooo.removeValue(forKey: expected) {
            expected += 1
            if !p.payload.isEmpty { received.append(p.payload) }
            if p.fin { peerFinished = true }
        }
        out(UdpWire.ack, UdpWire.ackBody(ack: UInt32(truncatingIfNeeded: expected), sack: sack()), now: now)
        maybeDone(now)
        return true
    }

    private func grow() {
        cwnd = cwnd < ssthresh ? cwnd + 1 : cwnd + 1 / cwnd
        if cwnd > 512 { cwnd = 512 }
    }

    private func sample(_ rtt: Int64) {
        let r = Double(rtt)
        if srtt == 0 {
            srtt = r
            rttvar = r / 2
        } else {
            rttvar = 0.75 * rttvar + 0.25 * abs(srtt - r)
            srtt = 0.875 * srtt + 0.125 * r
        }
        rto = min(max(srtt + 4 * rttvar, 200), 4000)
    }

    private func acked(_ ack: Int64, sack: UInt32, now: Int64) {
        guard ack <= nextSeq else { return }
        var progress = false
        func done(_ seq: Int64) {
            guard let p = inflight.removeValue(forKey: seq) else { return }
            if !p.again { sample(now - p.sentAt) }
            grow()
            progress = true
        }
        for seq in inflight.keys.sorted() where seq < ack { done(seq) }
        var highest: Int64 = -1
        for i in 0..<32 where (sack >> UInt32(i)) & 1 == 1 {
            let seq = ack + 1 + Int64(i)
            highest = seq
            done(seq)
        }
        if ack > lastAck {
            lastAck = ack
            if finSeq >= 0 && ack > finSeq { finAcked = true }
        }
        if highest >= 0 {
            var lost = false
            for seq in inflight.keys.sorted() {
                if seq > highest - 3 { break }
                guard let p = inflight[seq], Double(now - p.sentAt) >= max(srtt, 20) else { continue }
                resend(seq, now: now)
                lost = true
            }
            if lost && now >= recoveryUntil {
                ssthresh = max(4, (cwnd / 2).rounded(.down))
                cwnd = ssthresh
                recoveryUntil = now + (srtt > 0 ? Int64(srtt) : 100)
            }
        }
        if progress { pump(now) }
        maybeDone(now)
    }

    private func sack() -> UInt32 {
        var s: UInt32 = 0
        for i in 0..<32 where ooo[expected + 1 + Int64(i)] != nil { s |= 1 << UInt32(i) }
        return s
    }

    // both sides ended and ours was acknowledged: gone without a reset
    private func maybeDone(_ now: Int64) {
        if state == .open && finAcked && peerFinished { end(.finished, rst: false, now: now) }
    }

    // MARK: time

    public func tick(now: Int64) {
        guard state == .open else { return }
        if now - lastHeard > Self.silentMs {
            fail("the direct path is gone", now: now)
            return
        }
        if now - lastData > idleMs && finSeq < 0 && inflight.isEmpty && queue.isEmpty {
            finish(now: now)
            return
        }
        var lost = false
        for seq in inflight.keys.sorted() {
            guard let p = inflight[seq], Double(now - p.sentAt) >= rto else { continue }
            if p.tries >= Self.maxTries {
                fail("no answer on the direct path", now: now)
                return
            }
            resend(seq, now: now)
            lost = true
        }
        if lost {
            ssthresh = max(4, (cwnd / 2).rounded(.down))
            cwnd = 4
            rto = min(4000, rto * 2)
        }
        if now - lastSent > Self.keepAliveMs {
            out(UdpWire.ack, UdpWire.ackBody(ack: UInt32(truncatingIfNeeded: expected), sack: sack()), now: now)
        }
    }

    private func fail(_ why: String, now: Int64) {
        end(.failed(why), rst: !gotRst, now: now)
    }

    private func end(_ s: State, rst: Bool, now: Int64) {
        guard state == .open else { return }
        if rst { out(UdpWire.rst, [], now: now) }
        state = s
        queue = []
        inflight = [:]
    }
}
