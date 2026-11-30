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
        #expect(pc.info == String(localized: "action_backup_failed"))
        await pc.runAction("go-offline", check: check)
        #expect(pc.info == String(localized: "action_offline_done_ios"))
        await pc.runAction("delete-everything", check: check)
        #expect(service.actions == ["backup-now", "backup-now", "go-offline"], "only the two actions")

        service.level = "work"
        await pc.refresh()
        await pc.runAction("backup-now", check: check)
        #expect(service.actions.count == 3)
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

    private func model(_ service: FakeChat) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }
}
