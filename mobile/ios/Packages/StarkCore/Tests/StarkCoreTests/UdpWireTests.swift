import Foundation
import Testing
@testable import StarkCore

/// The direct UDP way's bytes (Udp.swift): the same as the PC (desktop/test/udp-direct.test.js) and Android (UdpTest.kt),
/// all three read from desktop/test/fixtures/udp-wire.json.
struct UdpWireTests {
    struct Wire: Decodable {
        struct Probe: Decodable { let role: UInt8; let nonce: String; let hex: String }
        struct DataPacket: Decodable { let seq: UInt32; let ack: UInt32; let payload: String; let fin: Bool; let hex: String }
        struct Ack: Decodable { let ack: UInt32; let sack: UInt32; let hex: String }
        struct Stun: Decodable { let tid: String; let request: String; let answer: String; let address: String; let port: Int; let mappedOnly: String }
        let key: String
        let session: String
        let probe: Probe
        let sessionKey: String
        let data: DataPacket
        let ack: Ack
        let stun: Stun
    }

    static let wire: Wire = {
        let root = (0..<7).reduce(URL(fileURLWithPath: #filePath)) { u, _ in u.deletingLastPathComponent() }
        let data = try! Data(contentsOf: root.appendingPathComponent("desktop/test/fixtures/udp-wire.json"))
        return try! JSONDecoder().decode(Wire.self, from: data)
    }()

    static func unhex(_ s: String) -> [UInt8] {
        stride(from: 0, to: s.count, by: 2).map { i in
            let a = s.index(s.startIndex, offsetBy: i)
            return UInt8(s[a..<s.index(a, offsetBy: 2)], radix: 16)!
        }
    }

    static func hex(_ b: [UInt8]) -> String { b.map { String(format: "%02x", $0) }.joined() }

    let w = Self.wire
    var key: [UInt8] { Self.unhex(w.key) }
    var session: [UInt8] { Self.unhex(w.session) }

    @Test func packetsAreTheSameBytesAsOnThePCAndAndroid() {
        let probe = UdpWire.packet(UdpWire.probe, session: session, key: key,
                                   body: UdpWire.probeBody(role: w.probe.role, nonce: Self.unhex(w.probe.nonce)))
        #expect(Self.hex(probe) == w.probe.hex)
        let skey = UdpWire.sessionKey(key, session: session)
        #expect(Self.hex(skey) == w.sessionKey)
        let data = UdpWire.packet(UdpWire.data, session: session, key: skey,
                                  body: UdpWire.dataBody(seq: w.data.seq, ack: w.data.ack, payload: Self.unhex(w.data.payload), fin: w.data.fin))
        #expect(Self.hex(data) == w.data.hex)
        let ack = UdpWire.packet(UdpWire.ack, session: session, key: skey, body: UdpWire.ackBody(ack: w.ack.ack, sack: w.ack.sack))
        #expect(Self.hex(ack) == w.ack.hex)
        #expect(UdpWire.type(data) == UdpWire.data)
        #expect(UdpWire.session(data) == session)
        #expect(UdpWire.open(data, key: skey) == UdpWire.dataBody(seq: 5, ack: 3, payload: Array("hi".utf8), fin: false))
        var bad = data
        bad[14] ^= 1
        #expect(UdpWire.open(bad, key: skey) == nil, "a changed byte")
        #expect(UdpWire.open(data, key: key) == nil, "another key")
        #expect(UdpWire.type(Array(data.prefix(20))) == nil, "too short")
        #expect(UdpWire.type(UdpWire.join(Array("XYZ".utf8), Array(data.dropFirst(3)))) == nil, "not SLU")
    }

    @Test func theSTUNAnswerGivesThePublicAddressFromXorMappedAddressOnly() {
        let tid = Self.unhex(w.stun.tid)
        #expect(Self.hex(UdpWire.stunRequest(tid: tid)) == w.stun.request, "20 bytes, no attribute, no app name")
        #expect(UdpWire.stunRequest(tid: tid).count == 20)
        let answer = Self.unhex(w.stun.answer)
        #expect(UdpWire.stunParse(answer, tid: tid) == DirectAddress(host: w.stun.address, port: w.stun.port))
        #expect(UdpWire.stunParse(answer, tid: [UInt8](repeating: 8, count: 12)) == nil, "another transaction")
        #expect(UdpWire.stunParse(Self.unhex(w.stun.mappedOnly), tid: tid) == nil, "MAPPED-ADDRESS alone")
        #expect(UdpWire.stunParse(UdpWire.stunRequest(tid: tid), tid: tid) == nil, "a request is no answer")
        #expect(UdpWire.stunParse(Array(answer.dropLast(2)), tid: tid) == nil, "cut short")
        #expect(UdpWire.isStun(answer))
        #expect(!UdpWire.isStun(Self.unhex(w.data.hex)))
        #expect(UdpWire.stunServers.map(\.host) == ["stun.cloudflare.com"])
        #expect(UdpWire.stunServers.map(\.port) == [3478])
    }

    @Test func candidatesOfThePCAreLiteralPublicIPv4AddressesOnly() {
        #expect(UdpWire.candidate(host: "8.8.4.4", port: 5000) == DirectAddress(host: "8.8.4.4", port: 5000))
        #expect(UdpWire.candidate(host: "192.168.1.2", port: 5000) == nil)
        #expect(UdpWire.candidate(host: "100.64.0.1", port: 5000) == nil)
        #expect(UdpWire.candidate(host: "stun.example.com", port: 5000) == nil)
        #expect(UdpWire.candidate(host: "2001:4860::1", port: 5000) == nil)
        #expect(UdpWire.candidate(host: "8.8.4.4", port: 0) == nil)
        #expect(UdpWire.candidate(host: "8.8.4.4", port: 1023) == nil)
        #expect(UdpWire.candidate(host: "8.8.4.4", port: 1024) != nil)
        #expect(UdpWire.candidate(host: nil, port: 5000) == nil)
    }

    @Test func theUDPRequestAndAnswerAreTheJSONThePCReads() throws {
        let req = UdpRequest(keyID: "AQIDBAUGBwg", session: "0102030405060708", candidates: [DirectAddress(host: "203.0.113.7", port: 40001)])
        let json = try JSONSerialization.jsonObject(with: JSONEncoder().encode(req)) as! [String: Any]
        #expect(json["key_id"] as? String == "AQIDBAUGBwg")
        #expect(json["session"] as? String == "0102030405060708")
        #expect((json["candidates"] as? [[String: Any]])?.first?["port"] as? Int == 40001)
        let answer = try JSONDecoder().decode(UdpAnswer.self, from: Data(#"{"candidates":[{"host":"198.51.100.4","port":40002}]}"#.utf8))
        #expect(answer.candidates == [DirectAddress(host: "198.51.100.4", port: 40002)])
        #expect(try JSONDecoder().decode(UdpAnswer.self, from: Data("{}".utf8)).candidates.isEmpty)
    }
}
