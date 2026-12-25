import Foundation
import Testing
@testable import StarkCore

/// The same cases as the Android app's DirectTest.kt that need no network
struct DirectTests {
    let keyID = (1...8).map(UInt8.init)
    let key = (0..<32).map(UInt8.init)

    func hex(_ b: [UInt8]) -> String { b.map { String(format: "%02x", $0) }.joined() }

    @Test func theSixtyEightBytesAreTheSameAsOnThePc() {
        // the same vector as desktop/test/phone-direct.test.js and DirectTest.kt
        let b = Direct.preamble(keyID: keyID, key: key, timeMs: 1_764_000_000_000, nonce: [UInt8](repeating: 0xAA, count: 16))
        #expect(b.count == Direct.preambleSize)
        #expect(hex(b) == "534c443101020304050607080000019ab697e800aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6b2a268ac92061ba1b7f82139e75651b1f06eee8f5a8d46fa6078e0d8ed8672f")
        // a new nonce every time: the PC accepts each one once
        #expect(Direct.preamble(keyID: keyID, key: key) != Direct.preamble(keyID: keyID, key: key))
    }

    @Test func theDirectWayComesBeforeTheRelay() {
        let home = ["192.168.0.47"]
        let h = Way.home("192.168.0.47")
        // at home: the home address first
        #expect(routeOrder(home: home, direct: true, relay: true, current: nil, homeAgain: false) == [h, .direct, .relay])
        // away: the way that worked, and the direct way before the relay even when the relay worked last
        #expect(routeOrder(home: home, direct: true, relay: true, current: .direct, homeAgain: false) == [.direct, h, .relay])
        #expect(routeOrder(home: home, direct: true, relay: true, current: .relay, homeAgain: false) == [.direct, h, .relay])
        // the direct way failed: the relay
        #expect(routeOrder(home: home, direct: false, relay: true, current: .relay, homeAgain: false) == [.relay, h])
        #expect(routeOrder(home: home, direct: false, relay: true, current: .direct, homeAgain: false) == [h, .relay])
        // after a minute away from home the home address goes first again
        #expect(routeOrder(home: home, direct: true, relay: true, current: .direct, homeAgain: true) == [h, .direct, .relay])
        // a PC without a relay: home only
        #expect(routeOrder(home: home, direct: false, relay: false, current: nil, homeAgain: false) == [h])
    }

    @Test func aDirectWayGoesOnlyToTheInternet() {
        for s in ["84.130.12.7", "2a02:810d:4b40::5", "2001:4860:4860::8888"] {
            #expect(Direct.isAllowed(Direct.literal(s)), "\(s)")
        }
        for s in ["192.168.0.2", "10.1.2.3", "172.20.0.1", "100.64.0.1", "127.0.0.1", "169.254.0.1", "::1", "fe80::1",
                  "fd00::1", "2001:db8::1", "2002:c000:204::1", "2001:0:4136::1", "ff02::1"] {
            #expect(!Direct.isAllowed(Direct.literal(s)), "\(s)")
        }
        #expect(Direct.isGlobalIPv6(Direct.literal("2a02:810d::7")))
        #expect(!Direct.isGlobalIPv6(Direct.literal("84.130.12.7")))
        // only literals: a name in an answer is never looked up
        #expect(Direct.literal("example.org") == nil)
        #expect(Direct.literal("") == nil)
        #expect(Direct.literal("1.2.3") == nil)
        #expect(Direct.literal("84.130.12.7") == .v4([84, 130, 12, 7]))
    }

    @Test func theTopBarNamesTheWay() throws {
        #expect(Hello(via: "direct").route == .direct)
        #expect(Hello(viaRelay: true, via: "relay").route == .relay)
        #expect(Hello(viaRelay: true).route == .relay)            // a PC before 2.7
        #expect(Hello().route == .home)
        #expect(Hello(via: "home").route == .home)
        let json = #"{"key_id":"AQIDBAUGBwg","key":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","expires_in":900,"ipv6":true,"mapped":null}"#
        let offer = try JSONDecoder().decode(DirectOffer.self, from: Data(json.utf8))
        #expect(Base64URL.decode(offer.keyID).map(Array.init) == keyID)
        #expect(Base64URL.decode(offer.key).map(Array.init) == key)
        #expect(offer.ipv6)
        #expect(offer.mapped == nil)
        #expect(!offer.udp, "a PC before the UDP way says nothing about it")
        let withUDP = #"{"key_id":"AQIDBAUGBwg","key":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","udp":true}"#
        #expect(try JSONDecoder().decode(DirectOffer.self, from: Data(withUDP.utf8)).udp)
    }
}
