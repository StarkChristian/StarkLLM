import Foundation
import Testing
@testable import StarkCore

/// The same cases as the Android app's PairingInfoTest.kt
struct PairingInfoTests {
    let fp = "Ab-_" + String(repeating: "x", count: 39)
    let code = "c0DE_-" + String(repeating: "z", count: 16)

    // the link desktop/phonelink.js puts into the QR code (URLSearchParams: "," becomes %2C, " " becomes +)
    func link(a: String = "192.168.0.47%2C10.0.0.5", p: String = "47615", f: String? = nil, c: String? = nil,
              v: String = "1", n: String = "GEEKOM+PC") -> String {
        "starkllm://pair?v=\(v)&n=\(n)&a=\(a)&p=\(p)&f=\(f ?? fp)&c=\(c ?? code)"
    }

    @Test func readsTheCodeOfThePc() throws {
        let info = try #require(PairingInfo.parse(link()))
        #expect(info.pcName == "GEEKOM PC")
        #expect(info.addresses == ["192.168.0.47", "10.0.0.5"])
        #expect(info.port == 47615)
        #expect(info.fingerprint == fp)
        #expect(info.code == code)
    }

    @Test func keepsOnlyHomeNetworkAddresses() {
        #expect(PairingInfo.parse(link(a: "85.1.2.3%2C172.20.1.2%2C127.0.0.1%2Cexample.com"))?.addresses == ["172.20.1.2"])
        #expect(PairingInfo.parse(link(a: "85.1.2.3")) == nil)
    }

    @Test func refusesEverythingElse() {
        let refused = [
            "https://www.starkllm.com/",
            "starkllm://other?v=1",
            "not a link at all",
            link(v: "2"),
            link(p: "0"),
            link(p: "70000"),
            link(f: "short"),
            link(c: "short"),
            link(c: "has spaces in it+++++++"),
            "starkllm://pair?v=1&a=192.168.0.47&p=47615&f=\(fp)",
        ]
        for text in refused {
            #expect(PairingInfo.parse(text) == nil, "\(text)")
        }
    }

    @Test func privateIpv4() {
        for s in ["10.0.0.1", "172.16.0.1", "172.31.255.255", "192.168.178.20"] {
            #expect(PairingInfo.isPrivateIPv4(s), "\(s)")
        }
        for s in ["172.15.0.1", "172.32.0.1", "8.8.8.8", "192.169.0.1", "192.168.0", "192.168.0.256", "192.168.0.01x", "::1", ""] {
            #expect(!PairingInfo.isPrivateIPv4(s), "\(s)")
        }
    }

    @Test func theNameOfThePcIsCleaned() {
        #expect(PairingInfo.parse(link(n: ""))?.pcName == "PC")
        #expect(PairingInfo.parse(link(n: "a%07b"))?.pcName == "ab")
        #expect(PairingInfo.parse(link(n: String(repeating: "x", count: 100)))?.pcName.count == 60)
    }

    @Test func theNameOfThePcHasNoDirectionMarks() throws {
        let marks: [UInt32] = [0x061C, 0x200E, 0x200F] + Array(0x202A...0x202E) + Array(0x2066...0x2069)
        for mark in marks {
            let c = String(try #require(Unicode.Scalar(mark)))
            let encoded = try #require("Office\(c) PC\(c)".addingPercentEncoding(withAllowedCharacters: .alphanumerics))
            #expect(PairingInfo.parse(link(n: encoded))?.pcName == "Office PC", "U+\(String(mark, radix: 16))")
            let answer = try JSONDecoder().decode(
                PairResponse.self, from: Data(#"{"device_id":"d","token":"t","pc_name":"Office\#(c) PC\#(c)"}"#.utf8))
            #expect(answer.pcName == "Office PC", "U+\(String(mark, radix: 16))")
        }
        #expect(PairingInfo.parse(link(n: "%E2%80%AE%E2%80%AC"))?.pcName == "PC")
    }

    @Test func otherScriptsKeepTheirName() throws {
        for name in ["\u{0645}\u{06A9}\u{200C}\u{0628}\u{0648}\u{06A9} \u{0622}\u{0646}\u{0627}", "Zo\u{00EB}\u{2019}s MacBook \u{1F4BB}"] {
            let encoded = try #require(name.addingPercentEncoding(withAllowedCharacters: .alphanumerics))
            #expect(PairingInfo.parse(link(n: encoded))?.pcName == name)
        }
    }

    @Test func theRelayIsTakenOnlyAsWssToAPublicName() throws {
        let base = "starkllm://pair?v=1&n=PC&a=192.168.0.47&p=47615&f=" + String(repeating: "A", count: 43)
            + "&c=" + String(repeating: "B", count: 22)
        let id = String(repeating: "C", count: 22)
        let ok = try #require(PairingInfo.parse(base + "&r=wss%3A%2F%2Frelay.starkllm.com&i=" + id))
        #expect(ok.relayURL == "wss://relay.starkllm.com")
        #expect(ok.relayID == id)
        #expect(PairingInfo.parse(base + "&r=ws%3A%2F%2Frelay.starkllm.com&i=" + id)?.relayURL == nil)
        #expect(PairingInfo.parse(base + "&r=wss%3A%2F%2F192.168.0.1&i=" + id)?.relayURL == nil)
        #expect(PairingInfo.parse(base + "&r=wss%3A%2F%2Frelay.starkllm.com")?.relayURL == nil)
        #expect(PairingInfo.parse(base)?.relayURL == nil)
        #expect(Relay.phoneURL(relayURL: "wss://relay.starkllm.com/", id: id)?.absoluteString
                == "wss://relay.starkllm.com/v1/phone?id=" + id)
    }

    @Test func theIdsOfAPcAtTheRelay() throws {
        let a = String(repeating: "A", count: 22), b = String(repeating: "B", count: 22), c = String(repeating: "C", count: 22)
        #expect(RelayIDs(current: nil) == nil && RelayIDs(current: "short") == nil)
        let ids = try #require(RelayIDs(current: a, earlier: a))
        #expect(ids.earlier == nil, "the same id twice is one")
        for nothing in [nil, a, "", "no id"] { #expect(ids.learning(nothing) == nil) }
        // to B, then to C before that move is over: A stays the earlier one, and naming it again changes nothing
        let move = try #require(ids.learning(b)), again = try #require(move.learning(c))
        #expect(move == RelayIDs(current: b, earlier: a) && again == RelayIDs(current: c, earlier: a))
        #expect(again.learning(a) == nil && again.moved == RelayIDs(current: c))
    }
}
