import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// "This PC" against a stand-in for the PC
@MainActor
struct ThisPCTests {
    @Test func itShowsWhatThePcServes() async {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        service.level = "manage"
        await pc.refreshPC()
        #expect(pc.status?.version == "2.7.0" && pc.engine?.textModel?.name == "qwen3:8b")
        #expect(pc.canManage && pc.hello?.level == "manage", "the level set on the PC meanwhile")
    }

    @Test func anOlderPcWithoutAStatusPage() async {
        let service = FakeChat()
        service.statusFails = .server
        let pc = model(service)
        await pc.refreshPC()
        #expect(pc.status == nil && pc.notice == nil && pc.engine != nil)
        service.statusFails = .unreachable
        await pc.refreshPC()
        #expect(pc.notice == String(localized: "error_unreachable_ios"))
    }

    @Test func aPcThatIsFullyOfflineIsSaidPlainlyUntilItAnswersAgain() async {
        let service = FakeChat()
        service.level = "manage"
        let pc = model(service)
        await pc.refresh()
        #expect(!pc.pcOffline && pc.canManage)
        service.statusFails = .pcOffline
        await pc.refreshPC()
        #expect(pc.pcOffline && pc.hello == nil)
        #expect(pc.connectionText == String(localized: "connection_pc_offline_ios"))
        #expect(pc.notice == String(localized: "error_pc_offline_ios"))
        // the PC answering again ends it
        service.statusFails = nil
        await pc.refresh()
        #expect(!pc.pcOffline && pc.connectionText == String(localized: "connected"))
    }

    @Test func anActionNeedsThePersonAndTheLevel() async {
        let service = FakeChat(), check = FakeCheck()
        service.level = "manage"
        let pc = model(service)
        await pc.refresh()
        check.answer = false
        await pc.runAction("backup-now", check: check)
        #expect(service.actions.isEmpty && check.asked == 1)
        check.answer = true
        await pc.runAction("backup-now", check: check)
        #expect(service.actions == ["backup-now"] && pc.info == String(localized: "action_backup_done") && pc.actionRunning == nil)
        service.actionOK = false
        await pc.runAction("backup-now", check: check)
        #expect(pc.notice == String(localized: "action_backup_failed") && pc.info == nil)
        service.actionOK = true
        await pc.runAction("go-offline", check: check)
        #expect(pc.notice == nil)
        await pc.runAction("delete-everything", check: check)
        #expect(service.actions == ["backup-now", "backup-now", "go-offline"], "only the two actions")

        service.level = "work"
        await pc.refresh()
        await pc.runAction("backup-now", check: check)
        #expect(service.actions.count == 3)
    }

    /// the PC answers before it acts: the app must not say that it is offline
    @Test func goingOfflineIsOnlyAccepted() async {
        let service = FakeChat(), check = FakeCheck()
        service.level = "manage"
        let pc = model(service)
        await pc.refresh()
        await pc.runAction("go-offline", check: check)
        #expect(pc.info == String(localized: "action_offline_accepted_ios") && pc.notice == nil)
        #expect(pc.info != "action_offline_accepted_ios", "the text exists")
        service.actionOK = false
        await pc.runAction("go-offline", check: check)
        #expect(pc.info == nil && pc.notice == String(localized: "action_offline_failed_ios"))
        #expect(pc.notice != "action_offline_failed_ios")
    }

    /// the Privacy page: nothing is claimed before the PC answered, and a PC that cannot be reached is not "offline"
    @Test func thePrivacyPageMarksOnlyWhatIsKnown() async {
        let service = FakeChat()
        let pc = model(service)
        #expect(PrivacyView.mode(pc) == nil)
        await pc.refresh()
        #expect(PrivacyView.mode(pc) == .connected)
        service.statusFails = .unreachable
        await pc.refreshPC()
        #expect(PrivacyView.mode(pc) == nil)
        service.statusFails = .pcOffline
        await pc.refreshPC()
        #expect(PrivacyView.mode(pc) == .offline)
        service.statusFails = nil
        await pc.refresh()
        #expect(PrivacyView.mode(pc) == .connected)
    }

    @Test func withoutAPasscodeNoAction() async {
        let service = FakeChat(), check = FakeCheck()
        service.level = "manage"
        check.isAvailable = false
        let pc = model(service)
        await pc.refresh()
        await pc.runAction("go-offline", check: check)
        #expect(service.actions.isEmpty && check.asked == 0 && pc.notice == String(localized: "app_lock_unavailable_ios"))
    }

    @Test func theTexts() throws {
        func backup(_ json: String) throws -> PCStatus.Backup { try JSONDecoder().decode(PCStatus.Backup.self, from: Data(json.utf8)) }
        #expect(ThisPCView.backup(try backup(#"{"enabled":false,"lastSuccess":1}"#)) == String(localized: "backup_off"))
        #expect(ThisPCView.backup(try backup(#"{"enabled":true}"#)) == String(localized: "backup_on"))
        let full = ThisPCView.backup(try backup(#"{"enabled":true,"lastSuccess":1000,"nextDue":90000000,"lastError":{}}"#), now: Date(timeIntervalSince1970: 3601))
        #expect(full.components(separatedBy: " · ").count == 3 && full.hasSuffix(String(localized: "backup_error")))
        #expect(ThisPCView.level("ask") == String(localized: "level_ask") && ThisPCView.level(nil) == "–")
        #expect(ThisPCView.model(nil, loading: true) == String(localized: "loading"))
    }

    @Test func aPcThatIsNoLongerUsedSendsNothing() async {
        let service = FakeChat()
        let queue = QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), keys: MemoryQueueKey())
        _ = queue.add(QueuedQuestion(pcID: "f", workspaceID: 1, text: "How much?"))
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!, queue: queue)
        pc.retire()
        await pc.sendWaiting()
        #expect(service.asked.isEmpty && queue.forPC("f").count == 1, "its questions go on waiting for it")
    }

    /// "pair again" is offered while another certificate answers at the PC's address, not when the PC is only away
    @Test func anotherDeviceAtItsAddressOffersPairing() async {
        let service = FakeChat()
        let pc = model(service)
        for (problem, offered) in [(Problem.wrongPC, true), (.unreachable, false), (.wrongPC, true), (.notReady, false), (.wrongPC, true)] {
            service.helloFails = problem
            await pc.refresh()
            #expect(pc.otherDevice == offered, "\(problem)")
        }
        service.helloFails = nil
        await pc.refresh()
        #expect(!pc.otherDevice && pc.hello != nil)
    }

    private func model(_ service: FakeChat) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }
}
