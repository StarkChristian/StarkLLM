import Foundation
import Testing
@testable import StarkCore

/// The Android app's ModelsTest.kt, plus the JSON of the phone link as the PC sends it
struct ModelsTests {
    @Test func cloudModelsAreRecognisedAsOnThePc() {
        for m in ["gpt-oss:120b-cloud", "kimi-k2:1t-cloud", "qwen3-coder:480b-cloud", "deepseek-v3.1:671b-cloud", "glm-4.6:cloud",
                  "GPT-OSS:20B-CLOUD", "library/model:cloud-preview", "minimax-m2:cloud"] {
            #expect(isCloudModel(m), "\(m)")
        }
        for m in ["", "llama3.2:3b", "qwen3:8b", "gemma3:12b", "mistral-small3.2:24b", "cloudy-llama:7b", "my-cloud/llama3:8b"] {
            #expect(!isCloudModel(m), "\(m)")
        }
    }

    @Test func theListOffersOnlyLocalModelsThatCanAnswer() {
        let fromPc = ["llama3.2:3b", "nomic-embed-text:latest", "gpt-oss:120b-cloud", "qwen3:8b", "glm-4.6:cloud", "mxbai-embed-large"]
        #expect(fromPc.filter(isChatModel) == ["llama3.2:3b", "qwen3:8b"])
    }

    private func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try JSONDecoder().decode(type, from: Data(json.utf8))
    }

    @Test func pairingAndHello() throws {
        let pair = try decode(PairResponse.self, #"{"device_id":"d1","token":"t","pc_name":"GEEKOM","version":"2.7.0","extra":1}"#)
        #expect(pair.deviceID == "d1" && pair.token == "t" && pair.pcName == "GEEKOM" && pair.level == "work")
        let hello = try decode(Hello.self, #"{"pc_name":"GEEKOM","signed_in":true,"level":"manage","via":"relay"}"#)
        #expect(hello.signedIn && hello.level == "manage" && hello.route == .relay)
        // no PC up to 2.8.3 sends features: no web search for a phone
        #expect(!hello.searchesWeb)
        #expect(try decode(Hello.self, #"{"features":["something","web_search"]}"#).searchesWeb)
        // the PC's own id at the relay (2.10); one that is no id is left out and the hello stays good
        let id = String(repeating: "A", count: 22)
        #expect(try decode(Hello.self, #"{"relay_id":"\#(id)"}"#).relayID == id)
        for other in ["{}", #"{"relay_id":null}"#, #"{"relay_id":""}"#, #"{"relay_id":"a b"}"#, #"{"relay_id":5}"#] {
            #expect(try decode(Hello.self, other).relayID == nil, "\(other)")
        }
        #expect(try decode(Hello.self, #"{"relay_url":"wss://relay.starkllm.com"}"#).relayURL == "wss://relay.starkllm.com")
        for other in ["{}", #"{"relay_url":null}"#, #"{"relay_url":["wss://relay.starkllm.com"]}"#, #"{"relay_url":"ws://relay.starkllm.com"}"#] {
            #expect(try decode(Hello.self, other).relayURL == nil, "\(other)")
        }
        // an older PC sends no level: "work"
        #expect(try decode(Hello.self, "{}").level == "work")
    }

    @Test func requestsLeaveOutWhatIsNotSet() throws {
        let enc = JSONEncoder()
        enc.outputFormatting = .sortedKeys
        let pair = String(decoding: try enc.encode(PairRequest(code: "C", name: "iPhone")), as: UTF8.self)
        #expect(pair == #"{"code":"C","name":"iPhone"}"#)
        let asked = String(decoding: try enc.encode(PairRequest(code: "C", name: "iPhone", nonce: "N")), as: UTF8.self)
        #expect(asked == #"{"code":"C","name":"iPhone","nonce":"N"}"#)
        let chat = String(decoding: try enc.encode(ChatRequest(workspaceID: 3, message: "Hallo")), as: UTF8.self)
        #expect(chat == #"{"message":"Hallo","stream":true,"use_knowledge_base":false,"workspace_id":3}"#)
        let named = String(decoding: try enc.encode(ChatRequest(workspaceID: 3, message: "Hallo", requestID: "A-1")), as: UTF8.self)
        #expect(named.contains(#""request_id":"A-1""#) && !chat.contains("request_id"))
        #expect(String(decoding: try enc.encode(StopRequest(requestID: "A-1")), as: UTF8.self) == #"{"request_id":"A-1"}"#)
        let web = String(decoding: try enc.encode(ChatRequest(workspaceID: 3, message: "Hallo", useWebSearch: true)), as: UTF8.self)
        #expect(web.contains(#""use_web_search":true"#))
        let fresh = String(decoding: try enc.encode(ChatRequest(workspaceID: 3, message: "Hallo", freshDocumentIDs: [41, 42])), as: UTF8.self)
        #expect(fresh.contains(#""fresh_document_ids":[41,42]"#) && !chat.contains("fresh_document_ids"))
        #expect(try enc.encode(ChatRequest(workspaceID: 3, message: "Hallo", freshDocumentIDs: [])) == enc.encode(ChatRequest(workspaceID: 3, message: "Hallo")))
    }

    @Test func homeAndDeadlinesWithDefaults() throws {
        let home = try decode(Home.self, #"{"today":"2026-11-29","recent":[{"id":7,"filename":"a.pdf","letter_kind":"invoice","suspicious":true}]}"#)
        #expect(home.recent.first?.letterKind == "invoice")
        #expect(home.recent.first?.suspicious == true && home.recent.first?.aiNote == false)
        let d = try decode(Deadlines.self, #"{"deadlines":[{"key":"k","date":"2026-12-01","workspace_id":2}]}"#)
        #expect(d.deadlines.first?.state == "upcoming" && d.deadlines.first?.kind == "deadline" && d.deadlines.first?.workspaceID == 2)
    }

    @Test func errorsAsTheAndroidAppReadsThem() {
        func p(_ status: Int, _ body: String) -> Problem { Problem.of(status: status, body: Data(body.utf8)) }
        #expect(p(403, #"{"error":"not-paired"}"#) == .unpaired)
        #expect(p(403, #"{"error":"not-paired"}"#).removesPairing)
        #expect(p(503, #"{"error":"offline"}"#) == .pcOffline)
        #expect(p(410, #"{"error":"pairing-closed"}"#) == .codeClosed)
        #expect(p(403, #"{"error":"wrong-code"}"#) == .wrongCode)
        #expect(p(409, #"{"error":"too-many-devices"}"#) == .tooManyDevices)
        #expect(p(403, #"{"error":"not-allowed"}"#) == .notAllowed)
        #expect(p(403, #"{"error":"away-off"}"#) == .awayOff)
        #expect(p(403, #"{"error":"pair-at-home"}"#) == .pairAtHome)
        #expect(p(423, #"{"error":"pc-locked"}"#) == .pcLocked)
        #expect(p(401, "Unauthorized") == .notSignedIn)
        #expect(p(500, "boom") == .server)
        #expect(p(503, #"{"error":"engine-not-ready"}"#) == .notReady && p(429, #"{"error":"try-later"}"#) == .tooManyTries)
        // the engine may have had the request when it broke
        #expect(p(502, #"{"error":"engine-not-reached"}"#) == .server)
        for waits in [Problem.unreachable, .unreachableAway, .pcOffline, .notReady, .tooManyTries, .notSignedIn, .wrongPC, .awayOff, .pcLocked] {
            #expect(APIError(waits).staysWaiting && !APIError(waits, sent: true).staysWaiting)
        }
        for ends in [Problem.notAllowed, .server, .noAnswer, .unpaired] { #expect(!APIError(ends).staysWaiting) }
        #expect(!APIError(.notSignedIn).keepsForLater && !APIError(.wrongPC).keepsForLater && !APIError(.pcLocked).keepsForLater)
        #expect(!Problem.wrongPC.removesPairing)
        #expect(Problem.refusesWay(status: 403, body: Data(#"{"error":"direct-off"}"#.utf8)))
        #expect(!Problem.refusesWay(status: 403, body: Data(#"{"error":"not-allowed"}"#.utf8)))
    }

    @Test func pinIsSha256OfTheCertificateInBase64url() {
        // SHA-256 of the bytes "abc" (FIPS 180-2 test vector), as base64url without padding
        let der = Array("abc".utf8)
        #expect(Pin.fingerprint(ofCertificateDER: der) == "ungWv48Bz-pBQUDeXa4iI7ADYaOWF3qctBD_YfIAFa0")
        #expect(Pin.matches(certificateDER: der, pin: "ungWv48Bz-pBQUDeXa4iI7ADYaOWF3qctBD_YfIAFa0"))
        #expect(!Pin.matches(certificateDER: der, pin: "ungWv48Bz-pBQUDeXa4iI7ADYaOWF3qctBD_YfIAFa1"))
        #expect(Pin.isFingerprint("ungWv48Bz-pBQUDeXa4iI7ADYaOWF3qctBD_YfIAFa0"))
        #expect(!Pin.isFingerprint("too-short"))
    }

    @Test func whyADocumentCouldNotBeRead() throws {
        func r(_ json: String) throws -> UploadResult { try JSONDecoder().decode(UploadResult.self, from: Data(json.utf8)) }
        let new = try r(#"{"id":5,"status":"failed","reason":"index_model_mismatch","reindex_helps":true}"#)
        #expect(new.reason == "index_model_mismatch" && new.reindexHelps && new.readable == false)
        let old = try r(#"{"id":5,"status":"failed"}"#)
        #expect(old.reason == nil && !old.reindexHelps && old.readable == false)
        let odd = try r(#"{"id":5,"status":"indexed","reason":3,"reindex_helps":null}"#)
        #expect(odd.reason == nil && !odd.reindexHelps && odd.readable == true)
        #expect(Problem.reason(in: Data(#"{"detail":"x","reason":"empty_file"}"#.utf8)) == "empty_file")
        #expect(Problem.reason(in: Data(#"{"detail":"x"}"#.utf8)) == nil && Problem.reason(in: Data("<html>".utf8)) == nil)
    }
}
