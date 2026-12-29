import Foundation
import Testing
@testable import StarkLink
import StarkCore

/// How the phone takes the PC's next certificate without pairing again: every case of
/// desktop/test/fixtures/pin-rollover.json over real TLS, with certificates in place of the fixture's names.
@Suite(.serialized)
struct PinRolloverTests {
    struct Link: Decodable, Equatable { var id: String, pin: String, nextPin: String? }
    struct Said: Decodable { var next_pin: String?, pin_switch: String? }
    struct HelloCase: Decodable, CustomTestStringConvertible {
        var name: String, via: String, link: Link, hello: Said, then: Link
        var testDescription: String { name }
    }
    struct ConnectCase: Decodable, CustomTestStringConvertible {
        var name: String, link: Link, certificate: String, answer: String?, accepted: Bool, then: Link
        var testDescription: String { name }
    }
    struct ReadyCase: Decodable, CustomTestStringConvertible {
        var name: String, link: Link, header: String?
        var testDescription: String { name }
    }
    struct Cases: Decodable { var hello: [HelloCase], connect: [ConnectCase], ready: [ReadyCase] }

    static let cases: Cases = {
        var root = URL(fileURLWithPath: #filePath)
        while !FileManager.default.fileExists(atPath: root.appendingPathComponent("desktop/test/fixtures/pin-rollover.json").path) {
            precondition(root.path != "/", "desktop/test/fixtures/pin-rollover.json is missing")
            root.deleteLastPathComponent()
        }
        let data = try! Data(contentsOf: root.appendingPathComponent("desktop/test/fixtures/pin-rollover.json"))
        return try! JSONDecoder().decode(Cases.self, from: data)
    }()

    /// a certificate for every name of the fixture that a PC can show; other texts stay as they are
    private struct World {
        var certificates: [String: TestCertificate] = [:]

        init() throws {
            for name in ["CurrentCertificatePin", "NextCertificatePin", "SomeOtherDevicePin"] {
                certificates[name.padding(toLength: 43, withPad: "_", startingAt: 0)] = try TestCertificate()
            }
        }

        func real(_ name: String) -> String { certificates[name].map { Pin.fingerprint(ofCertificateDER: $0.der) } ?? name }
        func pins(_ link: Link) -> LinkPins { LinkPins(pin: real(link.pin), nextPin: link.nextPin.map(real)) }
    }

    /// what the app's store does: the change is made to what is stored
    private final class Store: @unchecked Sendable {
        private let lock = NSLock()
        private var _pins: LinkPins
        private var _writes = 0
        let works: Bool
        var pins: LinkPins { lock.withLock { _pins } }
        var writes: Int { lock.withLock { _writes } }

        init(_ pins: LinkPins, works: Bool = true) { (_pins, self.works) = (pins, works) }

        func keep(_ over: String, _ next: String?) -> LinkPins? {
            lock.withLock {
                _writes += 1
                guard works else { return nil }
                _pins = _pins.after(helloOver: over, announcing: next)
                return _pins
            }
        }
    }

    private func link(to pc: FakePC, _ store: Store, token: String? = "TOKEN", keeps: Bool = true) throws -> PhoneLink {
        let keep: (@Sendable (String, String?) -> LinkPins?)? = keeps ? { @Sendable over, next in store.keep(over, next) } : nil
        return try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: store.pins.pin, nextPin: store.pins.nextPin, token: token,
                             keepPins: keep)
    }

    private func said(_ next: String?, _ day: String? = nil) -> String {
        (next.map { #","next_pin":"\#($0)""# } ?? "") + (day.map { #","pin_switch":"\#($0)""# } ?? "")
    }

    @Test func theFixtureHasItsEighteenCases() {
        #expect(Self.cases.hello.count == 9 && Self.cases.connect.count == 7 && Self.cases.ready.count == 2)
        #expect((Self.cases.hello.map { ($0.link.id, $0.then.id) } + Self.cases.connect.map { ($0.link.id, $0.then.id) }).allSatisfy { $0 == $1 })
    }

    @Test(arguments: cases.hello) func hello(_ c: HelloCase) async throws {
        let world = try World()
        #expect(c.via == "pin")
        let pc = try await FakePC(certificate: world.certificates[c.link.pin])
        defer { Task { await pc.stop() } }
        pc.helloExtra = said(c.hello.next_pin.map(world.real), c.hello.pin_switch)
        let store = Store(world.pins(c.link)), link = try link(to: pc, store)
        let hello = try await link.hello()
        #expect(hello.pinSwitch == c.hello.pin_switch)
        #expect(store.pins == world.pins(c.then))
        #expect(await link.pins == world.pins(c.then))
        #expect(store.writes == (c.link == c.then ? 0 : 1), "nothing is written when nothing changes")
    }

    @Test(arguments: cases.connect) func connect(_ c: ConnectCase) async throws {
        let world = try World()
        let pc = try await FakePC(certificate: try #require(world.certificates[c.certificate]))
        defer { Task { await pc.stop() } }
        // these cases are about the certificate: the PC goes on saying what the phone knows
        pc.helloExtra = said(c.link.nextPin.map(world.real))
        pc.helloStatus = c.answer.flatMap(Int.init)
        let store = Store(world.pins(c.link)), link = try link(to: pc, store)
        await link.setReadTimeout(.milliseconds(300))
        let answer: Result<Hello, Error>
        do { answer = .success(try await link.hello()) } catch { answer = .failure(error) }
        if c.accepted {
            #expect(!pc.requests.isEmpty, "the PC was asked")
            #expect((try? answer.get()) != nil || c.answer != "200")
        } else {
            #expect(pc.requests.isEmpty, "nothing is sent to another device")
            #expect(throws: APIError.self) { try answer.get() }
            if case .failure(let e) = answer { #expect((e as? APIError)?.problem == .wrongPC) }
        }
        #expect(store.pins == world.pins(c.then))
        #expect(await link.pins == world.pins(c.then))
    }

    @Test(arguments: cases.ready) func ready(_ c: ReadyCase) async throws {
        let world = try World()
        let pc = try await FakePC(certificate: world.certificates[c.link.pin])
        defer { Task { await pc.stop() } }
        pc.helloExtra = said(c.link.nextPin.map(world.real))
        let link = try link(to: pc, Store(world.pins(c.link)))
        _ = try await link.hello()
        _ = try await link.inboxCount()
        #expect(pc.requests.map { $0.headers[nextPinHeader] } == [c.header.map { [world.real($0)] } ?? [], []], "on hello only")
    }

    // MARK: beyond the fixture

    /// the PC must not hear "ready" from a phone that forgets the next certificate with the next start
    @Test func whatCouldNotBeStoredIsNotUsed() async throws {
        let world = try World(), names = Self.cases.connect[0].link
        let pc = try await FakePC(certificate: world.certificates[names.pin])
        defer { Task { await pc.stop() } }
        pc.helloExtra = said(world.real(names.nextPin!))
        let store = Store(LinkPins(pin: pc.pin), works: false), link = try link(to: pc, store)
        _ = try await link.hello()
        _ = try await link.hello()
        #expect(await link.pins == LinkPins(pin: pc.pin))
        #expect(store.writes == 2, "tried again")
        #expect(pc.requests.allSatisfy { $0.headers[nextPinHeader].isEmpty })
    }

    /// the share extension accepts both and changes nothing; an answer to nobody's token counts for nothing
    @Test(arguments: [(true, false), (false, true)]) func onlyTheAppItselfWithItsTokenPromotes(token: Bool, keeps: Bool) async throws {
        let world = try World(), names = Self.cases.connect[0].link, pins = world.pins(names)
        let pc = try await FakePC(certificate: world.certificates[names.nextPin!])
        defer { Task { await pc.stop() } }
        let store = Store(pins), link = try link(to: pc, store, token: token ? "T" : nil, keeps: keeps)
        #expect(try await link.hello().pcName == "Demo-PC")
        #expect(await link.pins == pins)
        #expect(store.pins == pins && store.writes == 0)
    }

    /// another request over the next certificate works, and is no hello
    @Test func onlyAHelloPromotes() async throws {
        let world = try World(), names = Self.cases.connect[0].link, pins = world.pins(names)
        let pc = try await FakePC(certificate: world.certificates[names.nextPin!])
        defer { Task { await pc.stop() } }
        let store = Store(pins), link = try link(to: pc, store)
        #expect(try await link.inboxCount() == 3)
        #expect(store.pins == pins)
        _ = try await link.hello()
        #expect(store.pins == LinkPins(pin: pc.pin) && store.writes == 1)
        #expect(try await link.inboxCount() == 3)
    }

    /// a next_pin that is no text does not spoil the hello and changes nothing; null is none
    @Test(arguments: [("7", true), (#"{"a":1}"#, true), (#""""#, true), ("null", false)]) func anOddNextPin(json: String, stays: Bool) async throws {
        let world = try World(), names = Self.cases.connect[0].link, pins = world.pins(names)
        let pc = try await FakePC(certificate: world.certificates[names.pin])
        defer { Task { await pc.stop() } }
        pc.helloExtra = #","next_pin":\#(json),"pin_switch":3"#
        let store = Store(pins)
        #expect(try await link(to: pc, store).hello().pinSwitch == nil)
        #expect(store.pins == (stays ? pins : LinkPins(pin: pins.pin)))
    }
}
