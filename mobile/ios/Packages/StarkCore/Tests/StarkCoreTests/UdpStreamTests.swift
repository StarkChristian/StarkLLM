import Foundation
import Testing
@testable import StarkCore

/// The reliable stream of the direct UDP way (UdpStream.swift) on a virtual clock: everything arrives in order over a
/// link that loses, duplicates and reorders packets; the end of both sides; resets; silence and idleness.
struct UdpStreamTests {
    static let key = [UInt8](repeating: 7, count: 32)
    static let session: [UInt8] = [1, 2, 3, 4, 5, 6, 7, 8]

    /// SplitMix64: the same link every run
    struct Seeded {
        var state: UInt64
        mutating func next() -> UInt64 {
            state &+= 0x9E37_79B9_7F4A_7C15
            var z = state
            z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
            z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
            return z ^ (z >> 31)
        }
        mutating func unit() -> Double { Double(next() >> 11) / Double(1 << 53) }
    }

    /// two streams joined by a link; `loss` of the packets is lost, 5 % come twice, each takes 2 to 16 ms
    final class Link {
        let a: UdpStream
        let b: UdpStream
        var now: Int64 = 0
        var rnd: Seeded
        let loss: Double
        var cut = false
        private var inAir: [(at: Int64, to: UdpStream, packet: [UInt8])] = []
        var gotA: [UInt8] = []
        var gotB: [UInt8] = []
        private var nextTick: [ObjectIdentifier: Int64] = [:]

        init(loss: Double, seed: UInt64 = 42, idleMs: Int64 = 60_000) {
            a = UdpStream(session: UdpStreamTests.session, key: UdpStreamTests.key, idleMs: idleMs, now: 0)
            b = UdpStream(session: UdpStreamTests.session, key: UdpStreamTests.key, idleMs: idleMs, now: 0)
            rnd = Seeded(state: seed)
            self.loss = loss
        }

        private func carry(from: UdpStream, to: UdpStream) {
            for p in from.takePackets() where !cut && rnd.unit() >= loss {
                let copies = rnd.unit() < 0.05 ? 2 : 1
                for _ in 0..<copies { inAir.append((now + 2 + Int64(rnd.next() % 15), to, p)) }
            }
        }

        private func settle() {
            carry(from: a, to: b)
            carry(from: b, to: a)
            gotA += a.takeReceived().flatMap { $0 }
            gotB += b.takeReceived().flatMap { $0 }
        }

        /// runs the clock in 1 ms steps until `done` or `limit` ms
        func run(until done: () -> Bool, limit: Int64 = 600_000) {
            settle()
            while !done() && now < limit {
                now += 1
                let due = inAir.filter { $0.at <= now }
                inAir.removeAll { $0.at <= now }
                for d in due { d.to.receive(d.packet, now: now) }
                for s in [a, b] {
                    let id = ObjectIdentifier(s)
                    if now >= nextTick[id, default: 0] {
                        s.tick(now: now)
                        nextTick[id] = now + s.nextTickMs
                    }
                }
                settle()
            }
        }

        func write(_ s: UdpStream, _ bytes: [UInt8]) {
            s.write(bytes, now: now)
            settle()
        }

        func finish(_ s: UdpStream) {
            s.finish(now: now)
            settle()
        }
    }

    static func bytes(_ n: Int, seed: UInt64) -> [UInt8] {
        var r = Seeded(state: seed)
        return (0..<n).map { _ in UInt8(truncatingIfNeeded: r.next()) }
    }

    @Test func everythingArrivesInOrderOverALossyLinkBothWays() {
        let link = Link(loss: 0.1)
        let one = Self.bytes(300 * 1024, seed: 1)
        let two = Self.bytes(80 * 1024 + 17, seed: 2)
        link.write(link.a, one)
        link.write(link.b, two)
        link.finish(link.a)
        link.finish(link.b)
        link.run { link.a.state != .open && link.b.state != .open }
        #expect(link.gotB == one)
        #expect(link.gotA == two)
        #expect(link.a.state == .finished)
        #expect(link.b.state == .finished)
        #expect(link.a.sent == one.count && link.a.queued == 0)
        #expect(link.now < 60_000, "a 300 KB answer over a 10 % lossy link takes less than a minute on the virtual clock")
    }

    @Test func aCleanLinkNeedsNoRetransmission() {
        let link = Link(loss: 0)
        let one = Self.bytes(64 * 1024, seed: 3)
        link.write(link.a, one)
        link.run { link.gotB.count == one.count }
        #expect(link.gotB == one)
        #expect(link.a.state == .open && link.b.state == .open, "writing ends nothing")
        #expect(link.b.inputEnded == false)
        link.finish(link.a)
        link.run { link.b.inputEnded }
        #expect(link.b.inputEnded)
        #expect(link.a.state == .open, "only one side ended")
    }

    @Test func packetsOfAnotherSessionOrKeyAreIgnored() {
        let s = UdpStream(session: Self.session, key: Self.key, now: 0)
        let other = UdpWire.packet(UdpWire.data, session: [9, 9, 9, 9, 9, 9, 9, 9], key: s.sessionKey,
                                   body: UdpWire.dataBody(seq: 0, ack: 0, payload: [1], fin: false))
        #expect(!s.receive(other, now: 1))
        let wrongKey = UdpWire.packet(UdpWire.data, session: Self.session, key: Self.key,
                                      body: UdpWire.dataBody(seq: 0, ack: 0, payload: [1], fin: false))
        #expect(!s.receive(wrongKey, now: 1))
        #expect(!s.receive(UdpWire.packet(UdpWire.rst, session: Self.session, key: Self.key), now: 1), "a reset without the session key")
        #expect(s.state == .open)
        #expect(s.takeReceived().isEmpty)
        #expect(s.takePackets().isEmpty, "nothing is answered")
    }

    @Test func aResetFromThePCEndsTheStreamWithoutAnAnswer() {
        let s = UdpStream(session: Self.session, key: Self.key, now: 0)
        #expect(s.receive(UdpWire.packet(UdpWire.rst, session: Self.session, key: s.sessionKey), now: 5))
        #expect(s.state == .failed("closed by the PC"))
        #expect(s.takePackets().isEmpty)
        s.write([1, 2, 3], now: 6)
        #expect(s.takePackets().isEmpty, "a closed stream sends nothing")
    }

    @Test func aSilentPathIsGoneAfter45SecondsAndTheStreamSaysSo() {
        let link = Link(loss: 0)
        link.cut = true
        link.run(until: { link.a.state != .open }, limit: 120_000)
        if case .failed(let why) = link.a.state { #expect(why == "the direct path is gone") } else { Issue.record("still open") }
        #expect(link.now > UdpStream.silentMs && link.now < UdpStream.silentMs + 2_000)
    }

    @Test func unansweredDataFailsAfterNineTries() {
        let link = Link(loss: 0)
        link.cut = true
        link.write(link.a, [1, 2, 3])
        link.run(until: { link.a.state != .open }, limit: 120_000)
        if case .failed(let why) = link.a.state { #expect(why == "no answer on the direct path") } else { Issue.record("still open") }
        #expect(link.now < UdpStream.silentMs)
    }

    @Test func anIdleStreamEndsItselfAndKeepAlivesHoldTheMappingMeanwhile() {
        let link = Link(loss: 0, idleMs: 60_000)
        link.write(link.a, [1])
        link.run(until: { link.a.state != .open && link.b.state != .open }, limit: 200_000)
        // both ended cleanly; they were still there after the 45 s of silence only because of the keep-alives
        #expect(link.a.state == .finished)
        #expect(link.b.state == .finished)
        #expect(link.now > 60_000, "not before the idle time")
        #expect(link.now < 70_000)
    }

    @Test func closeSendsAResetUnlessBothSidesEnded() {
        let s = UdpStream(session: Self.session, key: Self.key, now: 0)
        s.close(now: 1)
        let out = s.takePackets()
        #expect(out.count == 1 && UdpWire.type(out[0]) == UdpWire.rst)
        #expect(s.state == .failed("closed"))
    }
}
