import CryptoKit
import Foundation
import Network

/// Away from home, directly (docs/phone-away.md, "Direct connection"): the phone and the PC connect without the relay
/// where the networks allow it. Before TLS the phone sends 68 bytes: "SLD1", the key id, the time, a random nonce and
/// an HMAC-SHA256 over them; the PC answers one byte (`ack`), then the same pinned TLS as at home starts.
/// (Android: `Direct.kt`; PC: `desktop/phone-direct.js`)
public enum Direct {
    public static let preambleSize = 68
    public static let ack: UInt8 = 1
    static let magic = Array("SLD1".utf8)

    /// the 68 bytes before TLS; `timeMs` and `nonce` are given only by tests
    public static func preamble(keyID: [UInt8], key: [UInt8], timeMs: Int64 = Int64(Date().timeIntervalSince1970 * 1000),
                                nonce: [UInt8]? = nil) -> [UInt8] {
        precondition(keyID.count == 8 && key.count == 32)
        let nonce = nonce ?? randomBytes(16)
        precondition(nonce.count == 16)
        var head = magic + keyID
        withUnsafeBytes(of: UInt64(bitPattern: timeMs).bigEndian) { head += $0 }
        head += nonce
        let mac = HMAC<SHA256>.authenticationCode(for: head, using: SymmetricKey(data: key))
        return head + Array(mac)
    }

    public static func randomBytes(_ n: Int) -> [UInt8] {
        var g = SystemRandomNumberGenerator()
        return (0..<n).map { _ in UInt8.random(in: .min ... .max, using: &g) }
    }

    /// 2000::/3, without documentation (2001:db8::/32), Teredo (2001::/32) and 6to4 (2002::/16) addresses
    public static func isGlobalIPv6(_ a: IPAddressLiteral?) -> Bool {
        guard case .v6(let b) = a else { return false }
        guard b[0] & 0xE0 == 0x20 else { return false }
        let first = UInt16(b[0]) << 8 | UInt16(b[1])
        let second = UInt16(b[2]) << 8 | UInt16(b[3])
        if first == 0x2002 { return false }
        if first == 0x2001 && (second == 0x0DB8 || second == 0) { return false }
        return true
    }

    /// not a home network, carrier NAT (100.64/10), loopback, link-local or multicast address
    public static func isPublicIPv4(_ a: IPAddressLiteral?) -> Bool {
        guard case .v4(let b) = a else { return false }
        let x = b[0], y = b[1]
        if x == 0 || x == 10 || x == 127 || x >= 224 { return false }
        if x == 100 && (64...127).contains(y) { return false }
        if x == 169 && y == 254 { return false }
        if x == 172 && (16...31).contains(y) { return false }
        if x == 192 && y == 168 { return false }
        return true
    }

    /// where a direct connection may go: only the internet (an answer cannot send the phone into a home network)
    public static func isAllowed(_ a: IPAddressLiteral?) -> Bool { isPublicIPv4(a) || isGlobalIPv6(a) }

    /// an address in an answer of the PC; only a literal, never a name to look up
    public static func literal(_ s: String?) -> IPAddressLiteral? {
        guard let s, !s.isEmpty, s.count <= 45 else { return nil }
        guard s.allSatisfy({ $0.isHexDigit || $0 == ":" || $0 == "." }) else { return nil }
        if !s.contains(":") {
            guard s.filter({ $0 == "." }).count == 3, let v4 = IPv4Address(s) else { return nil }
            return .v4(Array(v4.rawValue))
        }
        guard let v6 = IPv6Address(s) else { return nil }
        return .v6(Array(v6.rawValue))
    }
}

/// An IP address written as a literal, as its bytes
public enum IPAddressLiteral: Equatable, Sendable {
    case v4([UInt8])
    case v6([UInt8])

    public var bytes: [UInt8] {
        switch self {
        case .v4(let b), .v6(let b): b
        }
    }
}

/// The PC's direct ways for this phone (`POST /phone/v1/direct/offer`, `desktop/phone-direct.js`)
public struct DirectOffer: Codable, Equatable, Sendable {
    public var keyID: String
    public var key: String
    public var expiresIn: Int
    /// the PC has an IPv6 address: the phone may try the IPv6 way
    public var ipv6: Bool
    /// a port on the PC's home router, when the user turned it on there
    public var mapped: DirectAddress?
    /// the PC offers IPv4 through NAT over UDP (it has a STUN server): the phone may try the UDP way
    public var udp: Bool

    enum CodingKeys: String, CodingKey {
        case keyID = "key_id", key, expiresIn = "expires_in", ipv6, mapped, udp
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        keyID = try c.decode(String.self, forKey: .keyID)
        key = try c.decode(String.self, forKey: .key)
        expiresIn = try c.decodeIfPresent(Int.self, forKey: .expiresIn) ?? 900
        ipv6 = try c.decodeIfPresent(Bool.self, forKey: .ipv6) ?? false
        mapped = try c.decodeIfPresent(DirectAddress.self, forKey: .mapped)
        udp = try c.decodeIfPresent(Bool.self, forKey: .udp) ?? false
    }
}

public struct DirectAddress: Codable, Equatable, Sendable {
    public var host: String
    public var port: Int

    public init(host: String, port: Int) {
        self.host = host
        self.port = port
    }
}

/// `POST /phone/v1/direct/punch`: this phone's IPv6 address and the port it bound
public struct PunchRequest: Codable, Equatable, Sendable {
    public var address: String
    public var port: Int
    public init(address: String, port: Int) {
        self.address = address
        self.port = port
    }
}

/// the PC's answer to a punch: its address and port, which the phone connects to at the same moment
public struct PunchAnswer: Codable, Equatable, Sendable {
    public var host: String
    public var port: Int

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        host = try c.decodeIfPresent(String.self, forKey: .host) ?? ""
        port = try c.decodeIfPresent(Int.self, forKey: .port) ?? 0
    }
}
