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
