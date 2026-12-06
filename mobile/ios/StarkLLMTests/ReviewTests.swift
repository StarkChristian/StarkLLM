import Foundation
import ImageIO
import StarkCore
import SwiftUI
import Testing
import UniformTypeIdentifiers
@testable import StarkLLM

/// Scenarios of the review of 1 December 2026 that had no test
@MainActor @Suite(.serialized)
struct ReviewTests {
    let letters = Workspace(id: 1, name: "Letters")

    private func model(_ service: FakeChat, id: String = "f", queue: QuestionQueue? = nil, unpaired: @escaping () -> Void = {}) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: id, deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!, queue: queue, retryEvery: .milliseconds(30), onUnpaired: unpaired)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }

    // MARK: roles and accounts

    @Test func theLevelFollowsThePcWhileTheAppIsOpen() async {
        let service = FakeChat()
        service.level = "ask"
        let pc = model(service)
        await pc.refresh()
        #expect(!pc.canSend && !pc.canManage)
        service.level = "manage"
        await pc.refreshPC()
        #expect(pc.canSend && pc.canManage)
        service.level = "later-version"
        await pc.refresh()
        #expect(!pc.canSend && !pc.canManage, "a level this app does not know gives no right")
    }

    @Test func signedOutOnThePcKeepsThePairingAndWhatIsShown() async {
        var unpaired = false
        let service = FakeChat()
        let pc = model(service) { unpaired = true }
        await pc.refresh()
        service.signedIn = false
        await pc.refresh()
        #expect(!unpaired && pc.workspaces?.count == 2 && pc.notice == String(localized: "several_accounts_ios"))
    }

    @Test func anotherPcWhileAnAnswerComesIn() async {
        let service = FakeChat()
        service.mode = .hang
        let one = model(service), two = model(FakeChat(), id: "g")
        let chat = one.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { !service.asked.isEmpty }
        one.retire()
        await until { !chat.isAnswering && !chat.settling }
        #expect(two.answering == nil && two.answered.isEmpty && two.recent.isEmpty)
    }

    // MARK: files

    @Test func twelveKindsOfFiles() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        for (name, mime) in [("a.pdf", "application/pdf"), ("b.txt", "text/plain"), ("c.csv", "text/csv"), ("d.epub", "application/epub+zip"),
                             ("e.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
                             ("f.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
                             ("g.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"), ("H.PDF", "application/pdf")] {
            let url = dir.appendingPathComponent(name)
            try Data("x".utf8).write(to: url)
            let file = try UploadFile.from(url)
            #expect(file.name == name && file.mimeType == mime, "\(name)")
            let type = try #require(UTType(filenameExtension: url.pathExtension))
            #expect(UploadFile.types.contains { type.conforms(to: $0) }, "\(name) can be chosen")
            file.delete()
        }
        let image = try #require(QRCode.image(of: "x"))
        for (type, out) in [(UTType.png, "png"), (.jpeg, "jpg"), (.heic, "jpg"), (.gif, "jpg"), (.tiff, "tiff")] {
            let data = NSMutableData()
            let to = try #require(CGImageDestinationCreateWithData(data, type.identifier as CFString, 1, nil))
            CGImageDestinationAddImage(to, image, nil)
            guard CGImageDestinationFinalize(to) else { continue }      // this machine cannot write it
            let url = dir.appendingPathComponent("photo.\(type.preferredFilenameExtension!)")
            try (data as Data).write(to: url)
            let file = try UploadFile.from(url, maxPixels: 4096)
            #expect(file.name.hasSuffix(out) || out == "jpg" && file.name.hasSuffix("jpeg"), "\(type) \(file.name)")
            file.delete()
        }
    }

    @Test func oddFiles() throws {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        func put(_ name: String, _ data: Data = Data("x".utf8)) throws -> URL {
            let url = dir.appendingPathComponent(name)
            try data.write(to: url)
            return url
        }
        func refused(_ url: URL) -> UploadFile.Refused? { do { try UploadFile.from(url).delete(); return nil } catch { return .of(error) } }
        #expect(refused(try put("empty.pdf", Data())) == .unreadable)
        #expect(refused(try put("noextension")) == .unreadable)
        #expect(refused(try put("x.zip")) == .unreadable)
        #expect(refused(try put("no-picture.heic")) == .unreadable)
        let large = try put("large.pdf")
        let handle = try FileHandle(forWritingTo: large)
        try handle.truncate(atOffset: UInt64(UploadFile.maxSize) + 1)
        #expect(refused(large) == .tooLarge)
        for name in ["\u{1F4C4} Brief \"M\u{FC}ller\".pdf", "\u{646}\u{627}\u{645}\u{647}.pdf", String(repeating: "a", count: 240) + ".pdf"] {
            let file = try UploadFile.from(try put(name))
            #expect(file.name == name)
            file.delete()
        }
    }

    // MARK: dates

    @Test func aBuddhistOrPersianDeviceDoesNotChangeTheYear() {
        for id in ["en@calendar=buddhist", "de@calendar=persian", "ar@calendar=islamic-umalqura", "ja@calendar=japanese", "tr@calendar=buddhist"] {
            let text = Dates.deadline("2026-12-03", locale: Locale(identifier: id), calendar: .auto)
            let digits = text.unicodeScalars.compactMap { $0.properties.numericValue.map { String(Int($0)) } }.joined()
            #expect(digits.contains("2026"), "\(id): \(text)")
        }
        #expect(Dates.show("2026-12-03", locale: Locale(identifier: "fa@calendar=gregorian"), calendar: .auto).contains("\u{6F1}\u{6F4}\u{6F0}\u{6F5}"))
    }

    @Test func theDayStaysInEveryTimeZone() throws {
        let d = try JSONDecoder().decode(Deadline.self, from: Data(#"{"key":"a","date":"2028-02-29","state":"soon"}"#.utf8))
        let before = NSTimeZone.default
        defer { NSTimeZone.default = before }
        for zone in ["Pacific/Pago_Pago", "Pacific/Kiritimati", "Europe/Berlin", "America/Sao_Paulo", "Asia/Tehran"] {
            NSTimeZone.default = try #require(TimeZone(identifier: zone))
            #expect(Dates.show("2028-02-29", locale: Locale(identifier: "de_DE"), calendar: .gregory) == "29.02.2028", "\(zone)")
            let event = try #require(CalendarEditor.event(for: d, in: .init()))
            var calendar = Calendar(identifier: .gregorian)
            calendar.timeZone = NSTimeZone.default
            let c = calendar.dateComponents([.year, .month, .day, .hour], from: event.startDate)
            #expect(c.year == 2028 && c.month == 2 && c.day == 29, "\(zone) \(c)")
        }
        #expect(Dates.show("2027-02-29") == "2027-02-29", "no such day: as the PC wrote it")
        #expect(Dates.show("2025-03-20", locale: Locale(identifier: "fa"), calendar: .persian).contains("\u{6F3}\u{6F0}"), "30 Esfand of a leap year")
    }

    /// the smallest WebP picture
    @Test func aWebPPicture() throws {
        let data = try #require(Data(base64Encoded: "UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA"))
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".webp")
        try data.write(to: url)
        for file in [try UploadFile.from(url), try UploadFile.from(imageData: data)] {
            #expect(file.name.hasSuffix(".webp") && file.mimeType == "image/webp")
            #expect(try Data(contentsOf: file.url) == data)
            file.delete()
        }
        #expect(UploadFile.types.contains { UTType.webP.conforms(to: $0) })
    }

    // MARK: answers

    /// shown a few times a second, but not one letter less: what is copied is what the PC sent
    @Test(arguments: [FakeChat.Mode.answer, .cutOff, .hang])
    func everyPieceOfAnAnswerArrives(mode: FakeChat.Mode) async throws {
        let service = FakeChat()
        service.mode = mode
        let text = "# Title\n\n  **bold**\u{A0}| a |\r\n|---|\n\t- item  \n```\ncode\n```\n\u{200F}\u{641}\u{1F600} end \n"
        service.pieces = (1...text.count).map { String(text.prefix($0)) }
        service.messages = []       // the saved chat does not replace what came in
        let pc = model(service), chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        if mode == .hang {
            await until { chat.lines.last?.text == text }
            chat.stop()
        }
        await until { !chat.isAnswering && !chat.settling }
        #expect(chat.lines.last?.text == text)
        #expect(Array((chat.lines.last?.text ?? "").unicodeScalars) == Array(text.unicodeScalars))
    }

    @Test func aMemoryWarningWhileAnAnswerComesIn() async throws {
        let service = FakeChat()
        service.mode = .hang
        let queue = QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), keys: MemoryQueueKey())
        _ = queue.add(QueuedQuestion(id: "w", pcID: "f", workspaceID: 1, text: "Waits"))
        let pc = model(service, queue: queue), chat = pc.newChat(in: letters)
        chat.input = "How much?"
        chat.send()
        await until { chat.lines.last?.text == "52" }
        for _ in 0..<20 { UIApplication.shared.perform(Selector(("_performMemoryWarning"))) }
        try await Task.sleep(for: .milliseconds(100))
        #expect(chat.isAnswering && chat.lines.last?.text == "52" && queue.forPC("f").map(\.id) == ["w"])
        chat.stop()
        await until { !chat.isAnswering && !chat.settling }
    }

    @Test func aCellIsReadWithItsColumn() {
        #expect(TableView.spoken("Price", "**52** euros") == "Price: 52 euros" && TableView.spoken("", "x") == "x")
    }

    // MARK: numbers

    /// in Arabic the words for one and two say the number themselves
    @Test func arabicOneAndTwo() throws {
        let path = try #require(Bundle.main.path(forResource: "ar", ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for key in ["deadline_in_days", "widget_locked"] {
            for (n, digit) in [(1, false), (2, false), (3, true), (11, true), (100, true)] {
                let text = String(format: bundle.localizedString(forKey: key, value: nil, table: nil), locale: Locale(identifier: "ar"), n)
                #expect(text.contains { $0.isNumber } == digit, "\(key) \(n): \(text)")
            }
        }
    }

    @Test(arguments: LocalizationTests.languages)
    func pluralForms(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for key in ["deadline_in_days", "widget_locked"] {
            for n in [0, 1, 2, 3, 11, 21, 100, 102] {
                let text = String(format: bundle.localizedString(forKey: key, value: nil, table: nil), locale: Locale(identifier: language), n)
                #expect(!text.contains("%") && !text.contains(key), "\(language) \(n) \(text)")
            }
        }
    }

    // MARK: sizes

    @Test func aLongChatOpensAtOnceAtItsEnd() async throws {
        let service = FakeChat()
        service.messages = (0..<600).map { SessionMessage(role: $0 % 2 == 0 ? "user" : "assistant",
                                                          content: String(repeating: "The answer is **here**.\n\n- one\n- two\n", count: 5)) }
        let pc = model(service), chat = pc.open(ChatSummary(id: 42, title: "x"), in: letters)
        await chat.appear()
        let took = try await show(NavigationStack { ChatView(model: chat, pc: pc) })
        #expect(took < .seconds(2), "\(took)")
    }

    @Test func manyChatsWorkspacesAndDeadlines() async throws {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        #expect(pc.recent.count <= 8)
        let list = (0..<500).map { #"{"key":"\#($0)","date":"2026-12-03","state":"soon","days":2,"sender":"S","text":"T"}"# }.joined(separator: ",")
        service.deadlineList = "{\"deadlines\":[\(list)]}"
        await pc.loadDeadlines()
        #expect(pc.deadlines?.count == 500)
        let took = try await show(NavigationStack { DeadlinesView(pc: pc) })
        #expect(took < .seconds(2), "\(took)")
    }

    private func show(_ view: some View) async throws -> Duration {
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.isHidden = false
        defer { window.isHidden = true }
        let start = ContinuousClock.now
        window.rootViewController = UIHostingController(rootView: view)
        window.layoutIfNeeded()
        await Task.yield()
        CATransaction.flush()
        return ContinuousClock.now - start
    }
}
