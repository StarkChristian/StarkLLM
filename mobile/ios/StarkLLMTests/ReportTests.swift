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
    private func open(_ service: FakeChat = FakeChat(), features: [String] = ["answer_reports"]) async -> (PCModel, ChatModel, FakeChat) {
        service.features = features
        if service.messages == nil {
            service.messages = [SessionMessage(id: 1, role: "user", content: "How much?"), SessionMessage(id: 2, role: "assistant", content: "52 euros"),
                                SessionMessage(id: 3, role: "user", content: "By when?"), SessionMessage(id: 4, role: "assistant", content: "Friday")]
        }
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: ["10.0.0.5"], port: 1, fingerprint: "f", deviceID: "device-1"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!, onUnpaired: {})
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

    @Test func theEmailHasTheFormatOfTheAndroidApp() {
        let report = AnswerReport(reason: "wrong", note: "It was 25")
        let with = Letter.about(report, answer: "52 euros\nby Friday", question: " How much? ", version: "2.9.0")
        #expect(with.body == "reason: wrong\nnote: It was 25\nquestion: How much?\nanswer: 52 euros\nby Friday\napp: StarkLLM for iPhone 2.9.0")
        let without = Letter.about(AnswerReport(reason: "offensive"), answer: "52 euros", question: nil, version: "2.9.0")
        #expect(without.body == "reason: offensive\nanswer: 52 euros\napp: StarkLLM for iPhone 2.9.0")
        #expect(with.subject == String(localized: "report_mail_subject") && Letter.address == "info@starkllm.com")
        #expect(Letter.empty.subject.isEmpty && Letter.empty.body.isEmpty)
    }

    @Test func aLongQuestionAndAnswerAreCut() {
        let flag = "\u{1F1E9}\u{1F1EA}", long = "a" + String(repeating: flag, count: 5000)
        let lines = Letter.about(AnswerReport(reason: "other"), answer: long, question: long, version: "1").body.split(separator: "\n")
        let whole = "a" + String(repeating: flag, count: 3999)
        #expect(lines == ["reason: other", "question: \(whole)", "answer: \(whole)", "app: StarkLLM for iPhone 1"])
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
            let host = UIHostingController(rootView: sheet)
            host.view.frame = CGRect(x: 0, y: 0, width: 320, height: 568)
            host.view.layoutIfNeeded()
            #expect(!host.view.subviews.isEmpty)
        }
    }
}
