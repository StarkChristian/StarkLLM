import CryptoKit
import Foundation

/// Away from home, directly over IPv4 through NAT (docs/phone-away.md, "Direct over UDP"; docs/phone-away-ios.md): the
/// same bytes as the PC (`desktop/udp-direct.js`) and Android (`Udp.kt`), checked against the shared
/// `desktop/test/fixtures/udp-wire.json`.
///
/// Packets: "SLU", type, 8-byte session id, body, 16-byte tag (HMAC-SHA256, cut). PROBE (1) and PROBE_ACK (2): role and
/// 8 random bytes, tagged with the direct key; DATA (16): flags (1 = FIN), seq, ack, payload; ACK (17): ack and 32 bits
/// of selective ACK; RST (19); these with the session key HMAC(direct key, "SLU1 data" | session id).
public enum UdpWire {
    public static let probe: UInt8 = 1
    public static let probeAck: UInt8 = 2
    public static let data: UInt8 = 16
    public static let ack: UInt8 = 17
    public static let rst: UInt8 = 19
    public static let rolePhone: UInt8 = 0
    public static let rolePC: UInt8 = 1
    public static let head = 12
    public static let tag = 16
    /// payload per packet, so a packet stays under 1280 bytes
    public static let mss = 1200
    static let magic = Array("SLU".utf8)
    static let stunCookie: UInt32 = 0x2112_A442

    public static func hmac(_ key: [UInt8], _ parts: [UInt8]...) -> [UInt8] {
        var h = HMAC<SHA256>(key: SymmetricKey(data: key))
        for p in parts { h.update(data: p) }
        return Array(h.finalize())
    }

    public static func sessionKey(_ key: [UInt8], session: [UInt8]) -> [UInt8] {
        hmac(key, Array("SLU1 data".utf8), session)
    }

    public static func packet(_ type: UInt8, session: [UInt8], key: [UInt8], body: [UInt8] = []) -> [UInt8] {
        precondition(session.count == 8)
        let head = join(magic, [type], session)
        return join(head, body, Array(hmac(key, head, body).prefix(tag)))
    }

    /// the type of a packet that starts with "SLU", or nil
    public static func type(_ b: [UInt8]) -> UInt8? {
        guard b.count >= head + tag, Array(b[0..<3]) == magic else { return nil }
        return b[3]
    }

    public static func session(_ b: [UInt8]) -> [UInt8] { Array(b[4..<12]) }

    /// the body when the tag is right, else nil (compared in constant time)
    public static func open(_ b: [UInt8], key: [UInt8]) -> [UInt8]? {
        guard b.count >= head + tag else { return nil }
        let h = Array(b[0..<head])
        let body = Array(b[head..<(b.count - tag)])
        let want = hmac(key, h, body).prefix(tag)
        var diff: UInt8 = 0
        for (x, y) in zip(want, b[(b.count - tag)...]) { diff |= x ^ y }
        return diff == 0 ? body : nil
    }

    public static func probeBody(role: UInt8, nonce: [UInt8]) -> [UInt8] {
        join([role], Array(join(nonce, [UInt8](repeating: 0, count: 8)).prefix(8)))
    }

    public static func dataBody(seq: UInt32, ack: UInt32, payload: [UInt8], fin: Bool) -> [UInt8] {
        join([fin ? 1 : 0], be(seq), be(ack), payload)
    }

    public static func ackBody(ack: UInt32, sack: UInt32 = 0) -> [UInt8] { join(be(ack), be(sack)) }

    public static func u32(_ b: [UInt8], at i: Int) -> UInt32 {
        var v: UInt32 = 0
        for k in 0..<4 { v = v << 8 | UInt32(b[i + k]) }
        return v
    }

    static func u16(_ b: [UInt8], at i: Int) -> Int {
        let hi = Int(b[i])
        let lo = Int(b[i + 1])
        return hi << 8 | lo
    }

    /// the parts one after another (written out: older compilers give up on long chains of `+` on byte arrays)
    static func join(_ parts: [UInt8]...) -> [UInt8] {
        var out: [UInt8] = []
        out.reserveCapacity(parts.reduce(0) { $0 + $1.count })
        for p in parts { out.append(contentsOf: p) }
        return out
    }

    static func be(_ v: UInt32) -> [UInt8] {
        var out: [UInt8] = []
        for shift: UInt32 in [24, 16, 8, 0] { out.append(UInt8(truncatingIfNeeded: v >> shift)) }
        return out
    }

    // MARK: STUN (RFC 8489)

    /// a plain binding request: 20 bytes, no attribute (it names no app)
    public static func stunRequest(tid: [UInt8]) -> [UInt8] {
        precondition(tid.count == 12)
        return join([0, 1, 0, 0], be(stunCookie), tid)
    }

    public static func isStun(_ b: [UInt8]) -> Bool {
        b.count >= 20 && b[0] & 0xC0 == 0 && u32(b, at: 4) == stunCookie
    }

    /// the IPv4 address and port of the XOR-MAPPED-ADDRESS in a binding success answer to `tid`, or nil (MAPPED-ADDRESS
    /// alone is not taken: a middlebox may rewrite it)
    public static func stunParse(_ b: [UInt8], tid: [UInt8]) -> DirectAddress? {
        guard isStun(b), b[0] == 0x01, b[1] == 0x01, Array(b[8..<20]) == tid else { return nil }
        let total = 20 + u16(b, at: 2)
        guard total <= b.count else { return nil }
        var i = 20
        var mapped: DirectAddress?
        while i + 4 <= total {
            let type = u16(b, at: i)
            let len = u16(b, at: i + 2)
            guard i + 4 + len <= total else { return nil }
            if type == 0x0020, len == 8, b[i + 5] == 1, mapped == nil {
                let port = u16(b, at: i + 6) ^ Int(stunCookie >> 16)
                let host = be(u32(b, at: i + 8) ^ stunCookie).map(String.init).joined(separator: ".")
                mapped = DirectAddress(host: host, port: port)
            }
            let padding = (4 - len % 4) % 4
            i += 4 + len + padding
        }
        return mapped
    }

    /// The public STUN servers, tried in this order: Cloudflare's (it already carries the relay's traffic and sees the
    /// public address and port of the request, nothing else). The same list as `DEFAULT_STUN` in `desktop/udp-direct.js`
    /// and `STUN_SERVERS` in `Udp.kt`.
    public static let stunServers: [(host: String, port: Int)] = [("stun.cloudflare.com", 3478)]

    /// A candidate from the PC, or nil: a literal public IPv4 address (never a name) and a port from 1024
    public static func candidate(host: String?, port: Int) -> DirectAddress? {
        guard let host, Direct.isPublicIPv4(Direct.literal(host)), (1024...65535).contains(port) else { return nil }
        return DirectAddress(host: host, port: port)
    }
}

/// `POST /phone/v1/direct/udp`: a session id (16 hex digits), the key id of the offer and this phone's public
/// address and port (from the STUN server)
public struct UdpRequest: Codable, Equatable, Sendable {
    public var keyID: String
    public var session: String
    public var candidates: [DirectAddress]

    enum CodingKeys: String, CodingKey { case keyID = "key_id", session, candidates }

    public init(keyID: String, session: String, candidates: [DirectAddress]) {
        self.keyID = keyID
        self.session = session
        self.candidates = candidates
    }
}

/// the PC's candidates for the UDP way
public struct UdpAnswer: Codable, Equatable, Sendable {
    public var candidates: [DirectAddress]

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        candidates = try c.decodeIfPresent([DirectAddress].self, forKey: .candidates) ?? []
    }

    enum CodingKeys: String, CodingKey { case candidates }
}
