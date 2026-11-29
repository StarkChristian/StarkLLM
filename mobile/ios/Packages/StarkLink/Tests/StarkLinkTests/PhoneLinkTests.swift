import Foundation
import NIOCore
import Testing
@testable import StarkLink
import StarkCore

/// The pinned connection against a stand-in for the PC (the cases of the Android app's PinnedApiTest and DirectTest
/// that need a server). The relay is tested against relay/server.js separately.
@Suite(.serialized)
struct PhoneLinkTests {
    @Test func helloOverThePinnedTlsCarriesTheToken() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let hello = try await link.hello()
        #expect(hello.pcName == "Demo-PC" && hello.signedIn && hello.route == .home)
        let request = try #require(pc.requests.first)
        #expect(request.uri == "/phone/v1/hello")
        #expect(request.headers.first(name: deviceHeader) == "TOKEN")
    }

    @Test func anotherCertificateGetsNoRequest() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let otherPin = Pin.fingerprint(ofCertificateDER: try TestCertificate().der)
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: otherPin, token: "TOKEN")
        await #expect {
            _ = try await link.hello()
        } throws: { ($0 as? APIError)?.problem == .wrongPC }
        try await Task.sleep(for: .milliseconds(100))
        #expect(pc.requests.isEmpty, "no request reached the other device")
    }

    @Test func onlyThePcItselfCanUnpair() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        await #expect {
            _ = try await link.checked(LinkRequest(.GET, "/phone/v1/forget-me"))
        } throws: { ($0 as? APIError)?.problem == .unpaired }
    }

    @Test func theNextAddressIsTriedAndRemembered() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let worked = Recorder()
        let link = try PhoneLink(addresses: ["no-such-pc.invalid", "127.0.0.1"], port: pc.port, fingerprint: pc.pin,
                                 token: "TOKEN", onAddressWorked: { worked.add($0) })
        _ = try await link.hello()
        #expect(worked.values == ["127.0.0.1"])
    }

    @Test func nothingAnswersIsUnreachable() async throws {
        let link = try PhoneLink(addresses: ["no-such-pc.invalid"], port: 47615, fingerprint: String(repeating: "A", count: 43), token: nil)
        await #expect {
            _ = try await link.hello()
        } throws: { ($0 as? APIError)?.problem == .unreachable }
    }

    @Test func theAnswerStreamsInAndKeepsSplitCharacters() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let texts = Recorder()
        let chatID = try await link.ask(ChatRequest(workspaceID: 1, message: "Hallo")) { texts.add($0) }
        #expect(chatID == 42)
        #expect(texts.values.last == "Grüße aus Köln")
        #expect(texts.values.allSatisfy { !$0.contains("\u{FFFD}") })
        #expect(pc.requests.first?.method == .POST)
    }

    @Test func chatsAreListedReadAndDeleted() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        #expect(try await link.chats(workspaceID: 1).map(\.title) == ["Strom"])
        #expect(try await link.session(chatID: 42).lines == [ChatLine(role: "user", text: "Hallo")])
        try await link.deleteChat(chatID: 42)
        #expect(pc.requests.last?.method == .DELETE && pc.requests.last?.uri == "/api/v1/chat/session/42")
    }

    @Test func aQuestionThatWentOutIsNeverSentTwice() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        // two addresses of the same PC: the second must not get the question again
        let link = try PhoneLink(addresses: ["127.0.0.1", "localhost"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        var question = try LinkRequest.json(.POST, "/api/v1/chat/", ChatRequest(workspaceID: 1, message: "Hallo"))
        question.headers.append(("X-Test-Drop", "1"))
        await #expect {
            _ = try await link.send(question)
        } throws: { ($0 as? APIError)?.problem == .unreachable }
        #expect(pc.requests.count == 1)
    }

    @Test func stopEndsAQuestionThatHasNoAnswerYet() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        var question = try LinkRequest.json(.POST, "/api/v1/chat/", ChatRequest(workspaceID: 1, message: "Hallo"))
        question.headers.append(("X-Test-Hang", "1"))
        let task = Task { [question] in try await link.send(question) }
        for _ in 0..<100 where pc.requests.isEmpty { try await Task.sleep(for: .milliseconds(20)) }
        task.cancel()
        await #expect(throws: CancellationError.self) { _ = try await task.value }
        #expect(pc.requests.count == 1)
    }

    // MARK: the direct way

    let keyID = (1...8).map(UInt8.init)
    let secret = (0..<32).map(UInt8.init)

    @Test func theDirectWayIsTheSamePinnedTls() async throws {
        let pc = try await FakePC(directKey: (keyID, secret))
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["no-such-pc.invalid"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        // the router port of a test is on this machine; the app accepts only public addresses (Direct.isAllowed)
        await link.setDirectForTesting(DirectTransport(host: "127.0.0.1", port: pc.port,
                                                       key: DirectKey(id: keyID, secret: secret, expiresAt: Date().addingTimeInterval(600))))
        let hello = try await link.hello()
        #expect(hello.pcName == "Demo-PC")
        #expect(await link.route == .direct)
    }

    @Test func aWrongKeyGetsNoAnswerAndFailsFast() async throws {
        let pc = try await FakePC(directKey: (keyID, secret))
        defer { Task { await pc.stop() } }
        let wrong = DirectTransport(host: "127.0.0.1", port: pc.port,
                                    key: DirectKey(id: keyID, secret: [UInt8](repeating: 9, count: 32), expiresAt: Date().addingTimeInterval(600)))
        let started = Date()
        await #expect(throws: (any Error).self) {
            _ = try await wrong.connect(group: .singletonMultiThreadedEventLoopGroup, timeout: .seconds(9))
        }
        #expect(Date().timeIntervalSince(started) < 5)
        let expired = DirectTransport(host: "127.0.0.1", port: pc.port,
                                      key: DirectKey(id: keyID, secret: secret, expiresAt: Date().addingTimeInterval(-1)))
        await #expect(throws: (any Error).self) {
            _ = try await expired.connect(group: .singletonMultiThreadedEventLoopGroup, timeout: .seconds(9))
        }
        #expect(pc.requests.isEmpty)
    }

    @Test func aDirectWayOnlyToTheInternet() async throws {
        let link = try PhoneLink(addresses: ["192.168.0.47"], port: 47615, fingerprint: String(repeating: "A", count: 43), token: nil)
        let key = DirectKey(id: keyID, secret: secret, expiresAt: Date().addingTimeInterval(600))
        await link.useDirect(host: "192.168.0.2", port: 47615, key: key)
        #expect(await link.hasDirect == false)
        await link.useDirect(host: "84.130.12.7", port: 47615, key: key)
        #expect(await link.hasDirect == true)
        await link.networkChanged()
        #expect(await link.hasDirect == false)
    }

    @Test func utf8PiecesBecomeText() {
        var s = UTF8Stream()
        s.append(Data([0x4B, 0xC3]))
        #expect(s.text == "K")
        s.append(Data([0xB6, 0x6C, 0x6E]))
        #expect(s.text == "Köln")
        s.append(Data([0xF0, 0x9F]))
        s.finish()
        #expect(s.text == "Köln\u{FFFD}")
    }
}

final class Recorder: @unchecked Sendable {
    private let lock = NSLock()
    private var _values: [String] = []
    func add(_ v: String) { lock.withLock { _values.append(v) } }
    var values: [String] { lock.withLock { _values } }
}
