import CryptoKit
import Foundation

/// The six-digit code this device and the PC both show while the person at the PC decides about the pairing: each side
/// works it out on its own from the pairing link and the nonce this device sends, so a request of another device shows
/// another code. The rule is `matchCode` in desktop/pair-confirm.js; the shared cases are in
/// desktop/test/fixtures/pair-match.json.
public enum PairMatch {
    /// 16 random bytes, new for every try
    public static func nonce() -> String {
        Base64URL.encode(SymmetricKey(size: .bits128).withUnsafeBytes { Data($0) })
    }

    public static func code(pairingCode: String, fingerprint: String, nonce: String) -> String {
        let text = "starkllm-match-v1\n\(fingerprint)\n\(nonce)"
        let mac = HMAC<SHA256>.authenticationCode(for: Data(text.utf8), using: SymmetricKey(data: Data(pairingCode.utf8)))
        // the first eight bytes as a number (big-endian), of it the last six decimal digits
        let number = mac.prefix(8).reduce(UInt64(0)) { $0 << 8 | UInt64($1) }
        let digits = String(number % 1_000_000)
        return String(repeating: "0", count: 6 - digits.count) + digits
    }
}
