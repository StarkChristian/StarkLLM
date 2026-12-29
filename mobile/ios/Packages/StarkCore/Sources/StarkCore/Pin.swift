import CryptoKit
import Foundation

/// The phone trusts the PC because of the fingerprint in the QR code it scanned, not because of who signed the PC's
/// certificate (it is self-signed): certificate pinning. A device in the same Wi-Fi that pretends to be the PC fails the
/// TLS handshake, before anything (the pairing code, the device token, a question) is sent. (Android: `Pinning.kt`)
public enum Pin {
    /// SHA-256 of the certificate (DER) in base64url without padding, as in the QR code
    public static func fingerprint(ofCertificateDER der: some DataProtocol) -> String {
        Base64URL.encode(Data(SHA256.hash(data: der)))
    }

    /// the certificate is the paired PC's: compared in constant time
    public static func matches(certificateDER der: some DataProtocol, pin: String) -> Bool {
        constantTimeEqual(Array(fingerprint(ofCertificateDER: der).utf8), Array(pin.utf8))
    }

    /// 43 characters of base64url: a SHA-256
    public static func isFingerprint(_ s: String) -> Bool { onlyChars(s, allowed: base64URL, length: 43...43) }

    static func constantTimeEqual(_ a: [UInt8], _ b: [UInt8]) -> Bool {
        guard a.count == b.count else { return false }
        var diff: UInt8 = 0
        for i in a.indices { diff |= a[i] ^ b[i] }
        return diff == 0
    }
}

/// The certificates of one paired PC that the phone accepts: the one in use, and the next one once the PC announced it, so
/// that a planned change needs no new pairing. The rules and cases are those of desktop/test/fixtures/pin-rollover.json.
public struct LinkPins: Equatable, Sendable {
    public var pin: String
    public var nextPin: String?

    public init(pin: String, nextPin: String? = nil) {
        self.pin = pin
        self.nextPin = nextPin
    }

    /// any other certificate is another device's
    public func accepts(_ fingerprint: String) -> Bool {
        [pin, nextPin].compactMap { $0 }.contains { Pin.constantTimeEqual(Array($0.utf8), Array(fingerprint.utf8)) }
    }

    /// What stays after a hello answered 200 with the phone's token, over a connection that showed `fingerprint`. Over the
    /// next certificate: that one is the only one from now on. Over the current one: what the PC says about the next one
    /// counts (none: it was withdrawn; one that is no fingerprint, or the current one: nothing changes).
    public func after(helloOver fingerprint: String, announcing next: String?) -> LinkPins {
        if fingerprint == pin {
            guard let next else { return LinkPins(pin: pin) }
            return Pin.isFingerprint(next) && next != pin ? LinkPins(pin: pin, nextPin: next) : self
        }
        return fingerprint == nextPin ? LinkPins(pin: fingerprint) : self
    }
}

/// base64url without padding (RFC 4648 section 5), as the PC writes fingerprints and keys
public enum Base64URL {
    public static func encode(_ data: Data) -> String {
        data.base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }

    public static func decode(_ s: String) -> Data? {
        guard s.allSatisfy({ base64URL.contains($0) || $0 == "=" }) else { return nil }
        var b = s.replacingOccurrences(of: "=", with: "")
            .replacingOccurrences(of: "-", with: "+")
            .replacingOccurrences(of: "_", with: "/")
        if b.count % 4 == 1 { return nil }
        b += String(repeating: "=", count: (4 - b.count % 4) % 4)
        return Data(base64Encoded: b)
    }
}
