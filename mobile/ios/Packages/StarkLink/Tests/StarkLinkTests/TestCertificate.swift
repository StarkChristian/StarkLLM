import CryptoKit
import Foundation
import NIOSSL

/// A self-signed EC P-256 certificate made in the test (like the PC's, desktop/selfcert.js), so no key is kept in git.
struct TestCertificate {
    let der: [UInt8]
    let certificate: NIOSSLCertificate
    let key: NIOSSLPrivateKey

    init(name: String = "StarkLLM phone link (test)") throws {
        let privateKey = P256.Signing.PrivateKey()
        let ecdsaWithSHA256 = DER.sequence(DER.oid([0x2A, 0x86, 0x48, 0xCE, 0x3D, 0x04, 0x03, 0x02]))
        let subject = DER.sequence(DER.set(DER.sequence(DER.oid([0x55, 0x04, 0x03]) + DER.tlv(0x0C, Array(name.utf8)))))
        let validity = DER.sequence(DER.tlv(0x17, Array("250101000000Z".utf8)) + DER.tlv(0x18, Array("20991231235959Z".utf8)))
        let serial = DER.tlv(0x02, [0x01] + (0..<8).map { _ in UInt8.random(in: 0...255) })
        let tbs = DER.sequence(
            DER.tlv(0xA0, DER.tlv(0x02, [0x02])) + serial + ecdsaWithSHA256 + subject + validity + subject
                + Array(privateKey.publicKey.derRepresentation)
        )
        let signature = try privateKey.signature(for: Data(tbs)).derRepresentation
        der = DER.sequence(tbs + ecdsaWithSHA256 + DER.tlv(0x03, [0x00] + Array(signature)))
        certificate = try NIOSSLCertificate(bytes: der, format: .der)
        key = try NIOSSLPrivateKey(bytes: Array(privateKey.pemRepresentation.utf8), format: .pem)
    }
}

enum DER {
    static func tlv(_ tag: UInt8, _ content: [UInt8]) -> [UInt8] {
        let n = content.count
        let length: [UInt8] = n < 0x80 ? [UInt8(n)]
            : n < 0x100 ? [0x81, UInt8(n)]
            : [0x82, UInt8(n >> 8), UInt8(n & 0xFF)]
        return [tag] + length + content
    }

    static func sequence(_ content: [UInt8]) -> [UInt8] { tlv(0x30, content) }
    static func set(_ content: [UInt8]) -> [UInt8] { tlv(0x31, content) }
    static func oid(_ encoded: [UInt8]) -> [UInt8] { tlv(0x06, encoded) }
}
