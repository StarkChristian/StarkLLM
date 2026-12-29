import Foundation
import NIOCore
import NIOSSL
import StarkCore

/// The TLS to the PC: its certificate must have the fingerprint from the pairing QR code, or the
/// next one that the PC announced over such a connection (`LinkPins`); no certificate authority is
/// trusted and the address is not checked (the PC's address changes). The PC's phone link speaks TLS 1.2 or later.
enum PinnedTLS {
    static func context() throws -> NIOSSLContext {
        var config = TLSConfiguration.makeClientConfiguration()
        config.minimumTLSVersion = .tlsv12
        // replaced by the pin check below (a custom callback overrides BoringSSL's verification)
        config.certificateVerification = .noHostnameVerification
        return try NIOSSLContext(configuration: config)
    }

    /// The handler that does the TLS handshake and checks the pin. A certificate with another fingerprint is recorded
    /// in `outcome`, so the caller can tell "another device answered" (nothing was sent to it) from a broken connection.
    static func handler(context: NIOSSLContext, pins: LinkPins, outcome: PinOutcome) throws -> NIOSSLClientHandler {
        try NIOSSLClientHandler(context: context, serverHostname: nil) { certificates, promise in
            guard let leaf = certificates.first, let der = try? leaf.toDERBytes(),
                  case let fingerprint = Pin.fingerprint(ofCertificateDER: der), pins.accepts(fingerprint) else {
                outcome.mismatch()
                promise.succeed(.failed)
                return
            }
            outcome.verified(fingerprint)
            promise.succeed(.certificateVerified)
        }
    }
}

/// Whether the TLS handshake met a certificate with another fingerprint, and whether the request went out
final class PinOutcome: @unchecked Sendable {
    private let lock = NSLock()
    private var _mismatch = false
    private var _sent = false
    private var _fingerprint: String?
    private var _silent = false

    func mismatch() { lock.withLock { _mismatch = true } }
    var wasMismatch: Bool { lock.withLock { _mismatch } }

    /// the paired PC itself is at the other end
    func verified(_ fingerprint: String) { lock.withLock { _fingerprint = fingerprint } }
    var wasVerified: Bool { fingerprint != nil }
    /// of the certificate it showed
    var fingerprint: String? { lock.withLock { _fingerprint } }

    /// the paired PC said nothing for too long
    func silent() { lock.withLock { _silent = true } }
    var wasSilent: Bool { lock.withLock { _silent } }

    /// the whole request was written over the pinned TLS
    func sent() { lock.withLock { _sent = true } }
    var wasSent: Bool { lock.withLock { _sent } }
}
