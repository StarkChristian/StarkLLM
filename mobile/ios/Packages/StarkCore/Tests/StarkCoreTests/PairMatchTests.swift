import Foundation
import Testing
@testable import StarkCore

/// The PC, Android and this app show the same six digits: the cases of desktop/test/fixtures/pair-match.json.
struct PairMatchTests {
    struct Cases: Decodable {
        struct One: Decodable { let c, f, nonce, code: String }
        let cases: [One]
    }

    @Test func theSameCodeAsOnThePc() throws {
        let root = (0..<7).reduce(URL(fileURLWithPath: #filePath)) { u, _ in u.deletingLastPathComponent() }
        let data = try Data(contentsOf: root.appendingPathComponent("desktop/test/fixtures/pair-match.json"))
        let cases = try JSONDecoder().decode(Cases.self, from: data).cases
        #expect(cases.count >= 3 && cases.contains { $0.code.hasPrefix("0") }, "a code that starts with a zero is among them")
        for one in cases {
            #expect(PairMatch.code(pairingCode: one.c, fingerprint: one.f, nonce: one.nonce) == one.code)
        }
    }

    @Test func everyTryHasItsOwnNonce() {
        let nonces = (0..<50).map { _ in PairMatch.nonce() }
        #expect(Set(nonces).count == 50)
        // what the PC takes (NONCE in desktop/pair-confirm.js)
        #expect(nonces.allSatisfy { $0.wholeMatch(of: /[A-Za-z0-9_-]{16,64}/) != nil })
    }

    @Test func theAnswersOfThePersonAtThePc() {
        func problem(_ status: Int, _ error: String) -> Problem { .of(status: status, body: Data(#"{"error":"\#(error)"}"#.utf8)) }
        #expect(problem(403, "pairing-refused") == .pairingRefused)
        #expect(problem(410, "pairing-timeout") == .pairingTimeout)
        #expect(problem(409, "pairing-busy") == .pairingBusy)
        #expect(!Problem.refusesWay(status: 403, body: Data(#"{"error":"pairing-refused"}"#.utf8)))
    }
}
