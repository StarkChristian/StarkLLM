import Foundation
import NIOCore
import NIOPosix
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

    /// A firewall drops the connection instead of refusing it: every address takes its whole time. All of them together
    /// must leave the relay its turn within the 20 s the app waits for a hello.
    @Test(arguments: [(1, 8_000), (2, 5_000), (4, 10_000), (8, 10_000)])
    func silentHomeAddressesLeaveTimeForTheRelay(count: Int, atMost: Int64) async throws {
        let silent = SilentHome()
        let link = try PhoneLink(addresses: (1...count).map { "192.168.0.\($0)" }, port: 1, fingerprint: "x", token: "TOKEN")
        await link.setHomeForTesting { silent.at($0) }
        await #expect { _ = try await link.hello() } throws: { ($0 as? APIError)?.problem == .unreachable }
        #expect(silent.tries.count == (count == 1 ? 2 : count), "one try for each of several addresses")
        #expect(Set(silent.tries.map(\.address)).count == count)
        #expect(silent.tries.reduce(0) { $0 + $1.ms } <= atMost)
    }

    @Test func nothingAnswersIsUnreachable() async throws {
        let link = try PhoneLink(addresses: ["no-such-pc.invalid"], port: 47615, fingerprint: String(repeating: "A", count: 43), token: nil)
        await #expect {
            _ = try await link.hello()
        } throws: { ($0 as? APIError)?.problem == .unreachable && ($0 as? APIError)?.keepsForLater == true }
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
        try await link.stopAnswer(requestID: "A-1")
        #expect(pc.requests.last?.method == .POST && pc.requests.last?.uri == "/api/v1/chat/stop")
        try await link.deleteChat(chatID: 42)
        #expect(pc.requests.last?.method == .DELETE && pc.requests.last?.uri == "/api/v1/chat/session/42")
    }

    @Test func anAnswerIsReportedAndTheReportTakenBack() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let path = "/api/v1/chat/message/7/report"
        #expect(try await link.reportAnswer(messageID: 7, report: AnswerReport(reason: "wrong", note: " ")) == .done)
        #expect(pc.requests.last?.method == .PUT && pc.requests.last?.uri == path)
        #expect(pc.bodies[path] == #"{"reason":"wrong"}"#, "an empty note is not sent")
        #expect(try await link.reportAnswer(messageID: 7, report: AnswerReport(reason: "other", note: "late")) == .done)
        let sent = try JSONDecoder().decode([String: String].self, from: Data((pc.bodies[path] ?? "").utf8))
        #expect(sent == ["reason": "other", "note": "late"])
        #expect(try await link.reportAnswer(messageID: 7, report: nil) == .done)
        #expect(pc.requests.last?.method == .DELETE && pc.requests.last?.uri == path && pc.requests.count == 3)
        // a PC that is too old, and an answer that is not there any more
        #expect(try await link.reportAnswer(messageID: 8, report: AnswerReport(reason: "wrong")) == .pcCannot)
        #expect(try await link.reportAnswer(messageID: 9, report: AnswerReport(reason: "wrong")) == .pcCannot)
        #expect(try await link.reportAnswer(messageID: 10, report: AnswerReport(reason: "wrong")) == .gone)
        await #expect {
            _ = try await link.reportAnswer(messageID: 11, report: AnswerReport(reason: "wrong"))
        } throws: { ($0 as? APIError)?.problem == .notAllowed }
    }

    @Test func theReminderDaysAheadAndAnOlderPCWithoutThem() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        #expect(try await link.deadlinesAhead() == DeadlinesAhead([.init(key: "a", date: "2027-01-21", remindOn: ["2027-01-18"])]))
        #expect(pc.requests.last?.method == .GET && pc.requests.last?.uri == "/api/v1/brief/ahead")
        let older = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "OLDER")
        #expect(try await older.deadlinesAhead() == nil)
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
        } throws: { ($0 as? APIError)?.problem == .unreachable && ($0 as? APIError)?.keepsForLater == false }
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

    /// 77: no answer at all; 79: silent in the middle of it. Another address is not tried: it is the same PC.
    @Test(arguments: [77, 79])
    func aPcThatIsSilentIsBusyNotAway(workspace: Int) async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1", "localhost"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        await link.setReadTimeout(.milliseconds(400))
        do {
            _ = try await link.chats(workspaceID: workspace)
            Issue.record("must not succeed")
        } catch let error as APIError {
            #expect(error.problem == .noAnswer && !error.keepsForLater)
        }
        #expect(pc.requests.count == 2, "a read is asked once more")
        #expect(try await link.hello().pcName == "Demo-PC", "the link goes on")
    }

    /// the limit is the silence between two pieces, not the whole answer (a slow way, a large answer)
    @Test func aSlowAnswerThatGoesOnIsNotCut() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        await link.setReadTimeout(.milliseconds(500))
        let start = ContinuousClock.now
        #expect(try await link.chats(workspaceID: 78).first?.title == "Strom")
        #expect(ContinuousClock.now - start > .milliseconds(1000) && pc.requests.count == 1)
    }

    /// what makes the model work is not a read: it may be silent longer
    @Test func aQuestionWaitsLonger() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        await link.setReadTimeout(.milliseconds(200))
        var question = try LinkRequest.json(.POST, "/api/v1/chat/", ChatRequest(workspaceID: 1, message: "Hallo"))
        question.headers.append(("X-Test-Hang", "1"))
        let over = Recorder()
        let task = Task { [question] in
            defer { over.add("over") }
            return try await link.send(question)
        }
        try await Task.sleep(for: .seconds(1))
        #expect(over.values.isEmpty && pc.requests.count == 1)
        task.cancel()
        _ = try? await task.value
    }

    /// the PC lost its power, or the network is gone, while the answer came in: it does not stay "being written" for ever
    @Test func anAnswerThatFallsSilentEnds() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN", moreHeaders: { [("X-Test-Half", "1")] })
        await link.setReadTimeout(.milliseconds(200))
        await link.setAnswerTimeout(.milliseconds(1200))
        let texts = Recorder(), start = ContinuousClock.now
        do {
            _ = try await link.ask(ChatRequest(workspaceID: 1, message: "Hallo"), onText: { texts.add($0) })
            Issue.record("must not succeed")
        } catch let error as APIError {
            #expect(error.problem == .noAnswer && error.sent)
        }
        #expect(ContinuousClock.now - start > .milliseconds(1100), "a model may pause longer than a read")
        #expect(texts.values.last == "Half" && pc.requests.count == 1, "what came stays, and the question is not sent twice")
    }

    /// the system itself asks whether the other end is still there: a dead connection ends after about 30 s
    @Test func connectionsNoticeADeadPeer() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let channel = try await HomeTransport(host: "127.0.0.1", port: pc.port).connect(group: MultiThreadedEventLoopGroup.singleton, timeout: .seconds(4))
        defer { channel.close(promise: nil) }
        #expect(try await channel.getOption(.socketOption(.so_keepalive)).get() != 0)
        #expect(try await channel.getOption(.tcpOption(.init(rawValue: TCP_KEEPALIVE))).get() == 10)
        #expect(try await channel.getOption(.tcpOption(.init(rawValue: TCP_KEEPINTVL))).get() == 5)
        #expect(try await channel.getOption(.tcpOption(.init(rawValue: TCP_KEEPCNT))).get() == 4)
    }

    /// takes the connection and never speaks TLS: not the PC, as far as the app knows
    @Test func aDeviceThatNeverSpeaksIsNotReached() async throws {
        let quiet = try await ServerBootstrap(group: MultiThreadedEventLoopGroup.singleton).bind(host: "127.0.0.1", port: 0).get()
        defer { quiet.close(promise: nil) }
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: quiet.localAddress!.port!, fingerprint: pc.pin, token: "TOKEN")
        await link.setReadTimeout(.milliseconds(200))
        do {
            _ = try await link.hello()
            Issue.record("must not succeed")
        } catch let error as APIError {
            #expect(error.problem == .unreachable)
        }
    }

    @Test func moreHeadersAreAskedForEachRequest() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let values = Recorder()
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN",
                                 moreHeaders: { values.values.last.map { [("X-StarkLLM-Calendar", $0)] } ?? [] })
        _ = try await link.hello()
        values.add("gregory")
        _ = try await link.hello()
        #expect(pc.requests.map { $0.headers.first(name: "X-StarkLLM-Calendar") } == [nil, "gregory"])
    }

    @Test func theNewDocumentsAndTheirCount() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        #expect(try await link.home().recent.map(\.warning) == [.scam])
        #expect(try await link.inboxCount() == 3)
    }

    @Test func theStatusAndAnAction() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        #expect(try await link.pcStatus().level == "manage")
        #expect(try await link.engineStatus().textModel?.status == "online")
        #expect(try await link.action("backup-now"))
        #expect(pc.requests.last?.method == .POST && pc.requests.last?.uri == "/phone/v1/actions/backup-now")
    }

    @Test func aRecordingBecomesText() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let heard = try await link.transcribe(audio: Data(repeating: 1, count: 5_000), fileName: "dictation.m4a", mimeType: "audio/mp4",
                                              uiLanguage: "fa", phoneLanguages: "fa,de")
        let request = try #require(pc.requests.first)
        #expect(request.uri == "/api/v1/voice/transcribe" && request.headers.first(name: "Content-Type")?.hasPrefix("multipart/form-data") == true)
        #expect(heard.text == request.headers.first(name: "Content-Length"), "trimmed, and every byte arrived")
        // the PC chooses among the user's languages; the app's and the phone's are only hints, and no language is forced
        let form = try #require(pc.bodies["/api/v1/voice/transcribe"])
        #expect(form.contains("name=\"languages\"\r\n\r\nauto\r\n") && form.contains("name=\"ui_language\"\r\n\r\nfa\r\n")
                && form.contains("name=\"phone_languages\"\r\n\r\nfa,de\r\n"))
        #expect(!form.contains("name=\"language\""))
        // a PC from before sends only the text
        #expect(heard.id == nil && heard.language == nil && !heard.uncertain && !heard.outside && heard.alternatives.isEmpty && !heard.offersChange)
    }

    @Test func aRecordingIsWrittenDownAgainAndLetGo() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let again = try await link.transcribeAgain(id: "r1", language: "de")
        #expect(again.text == "wie viel" && again.language == "de" && again.id == "r1")
        #expect(pc.bodies["/api/v1/voice/again"] == #"{"id":"r1","language":"de"}"# || pc.bodies["/api/v1/voice/again"] == #"{"language":"de","id":"r1"}"#)
        try await link.dictationDone(id: "r1", kept: true)
        let done = try #require(pc.bodies["/api/v1/voice/done"])
        #expect(done.contains(#""id":"r1""#) && done.contains(#""kept":true"#))
        #expect(pc.requests.map(\.uri).suffix(2) == ["/api/v1/voice/again", "/api/v1/voice/done"])
        // the PC no longer has it
        await #expect { _ = try await link.transcribeAgain(id: "old", language: "de") } throws: { ($0 as? APIError)?.detail.hasPrefix("410") == true }
    }

    @Test func aFileIsSentInPiecesWithProgress() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let file = try tempFile(1_000_000)
        defer { try? FileManager.default.removeItem(at: file) }
        let progress = Numbers()
        let answer = try await link.upload(workspaceID: 1, file: file, fileName: "brief.pdf", mimeType: "application/pdf") { progress.add($0) }
        #expect(answer.id == 7 && answer.readable == nil)
        let length = try #require(pc.requests.first?.headers.first(name: "Content-Length"))
        #expect(answer.filename == length, "all bytes of the form arrived")
        #expect(Int(length)! > 1_000_000)
        #expect(progress.values.count == 4 && progress.values.last == 1 && progress.values == progress.values.sorted())
        #expect(try await link.documentStatus(workspaceID: 1, documentID: 7).readable == true)
    }

    /// locked while it is sent: gone before the start, or (a folder cannot be read as a file) when its bytes are read
    @Test(arguments: [true, false])
    func aFileThatCannotBeReadIsSaidAndNotTriedAgain(gone: Bool) async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1", "localhost"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        if !gone { try FileManager.default.createDirectory(at: file, withIntermediateDirectories: true) }
        defer { try? FileManager.default.removeItem(at: file) }
        do {
            _ = try await link.upload(workspaceID: 1, file: file, fileName: "a.pdf", mimeType: "application/pdf") { _ in }
            Issue.record("must not succeed")
        } catch LinkError.fileUnreadable {
        } catch {
            Issue.record("\(error)")
        }
        #expect(try await link.hello().pcName == "Demo-PC", "the link goes on")
        #expect(pc.requests.filter { $0.uri.contains("upload") }.isEmpty)
    }

    @Test func theFormIsTheSameAsFromMemory() throws {
        let file = try tempFile(10)
        defer { try? FileManager.default.removeItem(at: file) }
        let r = LinkRequest.upload("/x", file: file, fileName: "a\"b\r\n.pdf", mimeType: "application/pdf")
        let before = String(decoding: try #require(r.body), as: UTF8.self)
        #expect(before.contains("name=\"file\"; filename=\"a%22b.pdf\"") && before.hasSuffix("application/pdf\r\n\r\n"))
        #expect(String(decoding: try #require(r.tail), as: UTF8.self).hasPrefix("\r\n--starkllm-"))
        #expect(try r.contentLength() == r.body!.count + 10 + r.tail!.count)
    }

    @Test func theReasonOfARefusedUploadArrives() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let file = try tempFile(3_000_000)
        defer { try? FileManager.default.removeItem(at: file) }
        await #expect {
            _ = try await link.upload(workspaceID: 9, file: file, fileName: "a.pdf", mimeType: "application/pdf") { _ in }
        } throws: { ($0 as? APIError)?.problem == .server && ($0 as? APIError)?.reason == "too_large" }
        #expect(pc.requests.count == 1)
    }

    @Test func aCancelledUploadStops() async throws {
        let pc = try await FakePC()
        defer { Task { await pc.stop() } }
        let link = try PhoneLink(addresses: ["127.0.0.1"], port: pc.port, fingerprint: pc.pin, token: "TOKEN")
        let file = try tempFile(60_000_000)
        defer { try? FileManager.default.removeItem(at: file) }
        let progress = Numbers()
        let task = Task { try await link.upload(workspaceID: 8, file: file, fileName: "a.pdf", mimeType: "application/pdf") { progress.add($0) } }
        // cancelled when the PC has seen the request and takes no more of it: not before, and never after the end
        for _ in 0..<5000 where pc.requests.isEmpty || progress.values.isEmpty { try await Task.sleep(for: .milliseconds(2)) }
        #expect(pc.requests.count == 1)
        task.cancel()
        // a cancel that does not work fails here instead of waiting for ever
        let release = Task {
            try await Task.sleep(for: .seconds(10))
            try await pc.readOn()
        }
        defer { release.cancel() }
        await #expect(throws: CancellationError.self) { _ = try await task.value }
        #expect((progress.values.last ?? 1) < 1)
        try? await pc.readOn()      // the connection may be gone already
        for _ in 0..<5000 where pc.closed.isEmpty { try await Task.sleep(for: .milliseconds(2)) }
        #expect(pc.closed == ["/api/v1/documents/8/upload"] && pc.completed.isEmpty, "the PC saw the break, and never the end")
        #expect(pc.requests.count == 1)
    }

    private func tempFile(_ size: Int) throws -> URL {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try Data(repeating: 7, count: size).write(to: url)
        return url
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

final class Numbers: @unchecked Sendable {
    private let lock = NSLock()
    private var _values: [Double] = []
    func add(_ v: Double) { lock.withLock { _values.append(v) } }
    var values: [Double] { lock.withLock { _values } }
}

final class Recorder: @unchecked Sendable {
    private let lock = NSLock()
    private var _values: [String] = []
    func add(_ v: String) { lock.withLock { _values.append(v) } }
    var values: [String] { lock.withLock { _values } }
}

/// Home addresses that never answer, without the waiting: it notes how long each would have been waited for
final class SilentHome: @unchecked Sendable {
    private let lock = NSLock()
    private var _tries: [(address: String, ms: Int64)] = []
    var tries: [(address: String, ms: Int64)] { lock.withLock { _tries } }

    func at(_ address: String) -> any Transport { Way(home: self, address: address) }

    private struct Way: Transport {
        let home: SilentHome
        let address: String

        func connect(group: EventLoopGroup, timeout: TimeAmount) async throws -> Channel {
            home.lock.withLock { home._tries.append((address, timeout.nanoseconds / 1_000_000)) }
            throw ChannelError.connectTimeout(timeout)
        }
    }
}
