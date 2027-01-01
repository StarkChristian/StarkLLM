import Foundation
import StarkCore
import StarkLink
import SwiftUI
import Testing
import UIKit
@testable import StarkLLM

/// "Report this answer" and "Write to StarkLLM" against a stand-in for the PC
@MainActor
struct ReportTests {
    private func open(_ service: FakeChat = FakeChat(), features: [String] = ["answer_reports"], checks: Duration = .seconds(30), reportsEvery: Duration = .seconds(60)) async -> (PCModel, ChatModel, FakeChat) {
        service.features = features
        if service.messages == nil {
            service.messages = [SessionMessage(id: 1, role: "user", content: "How much?"), SessionMessage(id: 2, role: "assistant", content: "52 euros"),
                                SessionMessage(id: 3, role: "user", content: "By when?"), SessionMessage(id: 4, role: "assistant", content: "Friday")]
        }
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: ["10.0.0.5"], port: 1, fingerprint: "f", deviceID: "device-1"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!, reportsEvery: reportsEvery,
                         checkEvery: checks, checkLimit: checks, onUnpaired: {})
        await pc.refresh()
        let chat = ChatModel(pc: pc, workspace: Workspace(id: 1, name: "Letters"), chatID: 42)
        await chat.appear()
        return (pc, chat, service)
    }

    @Test func onlySavedAnswersOfAPCThatKeepsReportsCanBeReported() async throws {
        let (pc, chat, service) = await open()
        #expect(chat.lines.map(chat.offersReport) == [false, true, false, true])
        #expect(!chat.offersReport(ChatLine(role: "assistant", text: "52", streaming: true, id: 2)))
        #expect(!chat.offersReport(ChatLine(role: "assistant", text: "52 euros")), "an older PC sends no number")
        #expect(!chat.offersReport(ChatLine(role: "assistant", text: "", id: 2)))
        service.helloFails = .pcOffline
        await pc.refresh()
        #expect(!pc.offersReports && !chat.lines.contains(where: chat.offersReport))
        let (_, old, _) = await open(features: ["web_search"])
        #expect(!old.lines.contains(where: old.offersReport))
    }

    private func saved(_ report: AnswerReport?) -> [SessionMessage] {
        [SessionMessage(id: 1, role: "user", content: "How much?"), SessionMessage(id: 2, role: "assistant", content: "changed", report: report),
         SessionMessage(id: 3, role: "user", content: "By when?"), SessionMessage(id: 4, role: "assistant", content: "Friday")]
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }

    /// reported on the PC (or another device) and taken back there, while the chat stays open here
    @Test func anOpenChatFollowsReportsMadeElsewhere() async {
        let (pc, chat, service) = await open(checks: .milliseconds(20), reportsEvery: .zero)
        pc.shownChat = chat
        let wrong = AnswerReport(reason: "wrong", note: "It was 25")
        service.messages = saved(wrong)
        await until { chat.lines[1].report == wrong }
        #expect(chat.lines.map(\.reported) == [false, true, false, false] && chat.lines[1].text == "52 euros", "only the mark changes")
        service.messages = saved(nil)
        await until { !chat.lines[1].reported }
        #expect(pc.notice == nil && pc.info == nil && service.reports.isEmpty)
    }

    @Test func theChatIsNotReadForReportsAtEveryCheckButWhenTheAppIsOpenAgain() async {
        let (pc, chat, service) = await open(checks: .milliseconds(20))
        pc.shownChat = chat
        service.messages = saved(AnswerReport(reason: "other"))
        let read = service.calls.filter { $0 == "session" }.count, hellos = service.calls.filter { $0 == "hello" }.count
        await until { service.calls.filter { $0 == "hello" }.count > hellos + 2 }
        #expect(service.calls.filter { $0 == "session" }.count == read && !chat.lines[1].reported)
        pc.setActive(false)
        pc.setActive(true)
        await until { chat.lines[1].reported }
    }

    @Test func aReportMadeHereIsNotUndoneByAnOlderReading() async {
        let (pc, chat, service) = await open()
        service.messages = saved(nil)
        service.sessionWaits = true
        let older = Task { await chat.syncReports() }
        await until { service.sessionWaiting }
        #expect(await chat.report(chat.lines[1], AnswerReport(reason: "wrong")) == .done)
        service.sessionWaits = false
        await older.value
        #expect(chat.lines[1].reported && pc.notice == nil)
    }

    @Test func aReportIsKeptWithTheAnswerAndTakenBack() async throws {
        let (pc, chat, service) = await open()
        let report = AnswerReport(reason: "wrong", note: "It was 25")
        #expect(await chat.report(chat.lines[1], report) == .done)
        #expect(chat.lines.map(\.reported) == [false, true, false, false] && chat.lines[1].report == report)
        #expect(await chat.report(chat.lines[1], nil) == .done)
        #expect(!chat.lines[1].reported && pc.notice == nil)
        #expect(service.reports == ["2 wrong It was 25", "2 -"], "one request each")
        #expect(chat.question(of: chat.lines[1]) == "How much?" && chat.question(of: chat.lines[3]) == "By when?")
    }

    @Test func aPCThatCannotAndAnAnswerThatIsGone() async throws {
        let (pc, chat, service) = await open()
        service.reported = .success(.pcCannot)
        #expect(await chat.report(chat.lines[1], AnswerReport(reason: "other")) == .pcCannot)
        #expect(pc.notice == String(localized: "report_pc_too_old") && !chat.lines[1].reported)
        service.reported = .success(.gone)
        service.messages = [SessionMessage(id: 3, role: "user", content: "By when?"), SessionMessage(id: 4, role: "assistant", content: "Friday")]
        #expect(await chat.report(chat.lines[1], AnswerReport(reason: "other")) == .gone)
        #expect(pc.info == String(localized: "report_gone") && pc.notice == nil && chat.lines.map(\.id) == [3, 4], "read again")
        service.reported = .failure(APIError(.notAllowed))
        #expect(await chat.report(chat.lines[1], AnswerReport(reason: "other")) == nil)
        #expect(pc.notice == PairingModel.text(for: .notAllowed) && !chat.lines[1].reported)
    }

    /// the six cases of the Android app's ReportSendTextTest (5afc9d5e4); only the name of the app differs
    @Test func theEmailHasTheFormatOfTheAndroidApp() {
        func body(_ answer: String, _ reason: String, _ note: String, _ version: String, _ question: String? = nil) -> String {
            Letter.about(AnswerReport(reason: reason, note: note), answer: answer, question: question, version: version).body
        }
        let smile = "\u{1F600}"
        func expect(_ body: String, _ expected: String, _ comment: Comment) { #expect(Array(body.utf8) == Array(expected.utf8), comment) }
        expect(body("Due on 3 January.", "wrong", "  It is the 4th ", "0.4.0"),
               "reason: wrong\nnote: It is the 4th\nanswer: Due on 3 January.\napp: StarkLLM for iPhone 0.4.0", "1: the note is trimmed")
        expect(body("Hi", "other", "   ", "0.4.0"), "reason: other\nanswer: Hi\napp: StarkLLM for iPhone 0.4.0", "2: no line for a blank note")
        expect(body("On 3 January.", "wrong", "", "0.4.0", " When is it due? "),
               "reason: wrong\nquestion: When is it due?\nanswer: On 3 January.\napp: StarkLLM for iPhone 0.4.0", "3: the question is trimmed")
        for none in [nil, "", " \n "] {
            expect(body("On 3 January.", "wrong", "", "0.4.0", none), "reason: wrong\nanswer: On 3 January.\napp: StarkLLM for iPhone 0.4.0", "3: no question")
        }
        let a = String(repeating: "a", count: 7999), q = String(repeating: "q", count: 7999)
        expect(body(a + smile + "tail", "wrong", "", "1"), "reason: wrong\nanswer: " + a + smile + "\napp: StarkLLM for iPhone 1", "4: a long answer")
        expect(body("a", "wrong", "", "1", q + smile + "tail"),
               "reason: wrong\nquestion: " + q + smile + "\nanswer: a\napp: StarkLLM for iPhone 1", "5: a long question")
        expect(body("a", "wrong", String(repeating: smile, count: 600), "1"),
               "reason: wrong\nnote: " + String(repeating: smile, count: 500) + "\nanswer: a\napp: StarkLLM for iPhone 1", "6: a long note")
        // the answer is not trimmed
        expect(body(" 52 euros\nby Friday\n", "offensive", "", "1"), "reason: offensive\nanswer:  52 euros\nby Friday\n\napp: StarkLLM for iPhone 1", "the answer as it is")
    }

    @Test func theEmailIsAddressedToStarkLLM() {
        let letter = Letter.about(AnswerReport(reason: "wrong"), answer: "a", question: nil, version: "1")
        #expect(letter.subject == String(localized: "report_mail_subject") && Letter.address == "info@starkllm.com")
        #expect(Letter.empty.subject.isEmpty && Letter.empty.body.isEmpty)
    }

    @Test func theMailOpensOnlyAfterATap() {
        let desk = MailDesk { true }
        #expect(desk.letter == nil && !desk.noAccount)
        desk.write(.empty)
        #expect(desk.letter == .empty && !desk.noAccount)
        desk.finished(sent: false)
        #expect(desk.letter == nil && !desk.sent)
        desk.write(.empty)
        desk.finished(sent: true)
        #expect(desk.letter == nil && desk.sent)
    }

    @Test func withoutAMailAccountTheAddressIsShown() {
        let desk = MailDesk { false }
        desk.write(.empty)
        #expect(desk.letter == nil && desk.noAccount)
    }

    @Test(arguments: LocalizationTests.languages)
    func theAddressIsALinkInEveryLanguage(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let text = try #require(Bundle(path: path)).localizedString(forKey: "contact_text", value: nil, table: nil)
        #expect(text.contains("%1$@") && text.contains("%2$lld"))
        let line = ContactLine.text
        let link = try #require(line.runs.first { $0.link != nil })
        #expect(String(line[link.range].characters) == Letter.address && link.link?.absoluteString == "mailto:info@starkllm.com")
    }

    /// the demo has no PC: App Review reports an answer there, also of a further question
    @Test func theDemoKeepsReports() async throws {
        let demo = DemoChatService()
        #expect(try await demo.hello().keepsReports)
        _ = try await demo.ask(ChatRequest(workspaceID: 1, chatID: 42, message: "And then?"), onChat: { _ in }, onText: { _ in })
        let lines = try await demo.session(chatID: 42).lines
        #expect(lines.count >= 4 && lines.allSatisfy { $0.id != nil } && lines.contains { $0.text == "And then?" })
        let id = try #require(lines.last?.id)
        #expect(try await demo.reportAnswer(messageID: id, report: AnswerReport(reason: "other")) == .done)
        #expect(try await demo.session(chatID: 42).lines.last?.reported == true)
        _ = try await demo.reportAnswer(messageID: id, report: nil)
        #expect(try await demo.session(chatID: 42).lines.last?.reported == false)
    }

    /// both pages are laid out, in both directions and with the largest text
    @Test(arguments: [false, true], [LayoutDirection.leftToRight, .rightToLeft])
    func theSheetIsDrawn(large: Bool, direction: LayoutDirection) async throws {
        let (pc, chat, _) = await open()
        for done in [nil, AnswerReport(reason: "wrong")] {
            let sheet = ReportSheet(chat: chat, pc: pc, line: chat.lines[1], done: done, desk: MailDesk { false })
                .dynamicTypeSize(large ? .accessibility5 : .large).environment(\.layoutDirection, direction)
            let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
            let window = UIWindow(windowScene: scene)
            window.frame = CGRect(x: 0, y: 0, width: 320, height: 568)
            window.rootViewController = UIHostingController(rootView: sheet)
            window.isHidden = false
            defer { window.isHidden = true }
            // the rows of the list are there
            func rows(_ view: UIView) -> Int { (view as? UICollectionView)?.visibleCells.count ?? view.subviews.map(rows).max() ?? 0 }
            for _ in 0..<20 where rows(window) == 0 { try await Task.sleep(for: .milliseconds(100)) }
            #expect(rows(window) > 0, "\(done == nil ? "choose" : "done")")
            // the title stands in the page, where it wraps: in the bar two buttons left it no room on a small iPhone
            func bar(_ view: UIView) -> UINavigationBar? { view as? UINavigationBar ?? view.subviews.lazy.compactMap(bar).first }
            func titles(_ object: NSObject) -> [NSObject] {
                let below = (object as? UIView)?.subviews ?? []
                let parts = (object.accessibilityElements ?? []).compactMap { $0 as? NSObject }
                let own = object.accessibilityLabel == String(localized: "report_title") && object.accessibilityTraits.contains(.header) ? [object] : []
                return own + (below + parts).flatMap(titles)
            }
            let low = try #require(bar(window)).accessibilityFrame.maxY
            #expect(titles(window).contains { $0.accessibilityFrame.minY >= low }, "the title in the page")
        }
    }
}
