import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Recent on Home reads the chats of at most 8 workspaces: the chosen one always, then the newest others. The PC lists
/// workspaces oldest first, so the first 8 left out every newer one (#672; the Android app's ChatListTest, #673).
@MainActor
struct RecentTests {
    /// twelve workspaces, oldest first as the PC lists them
    let twelve = (1...12).map { Workspace(id: $0, name: "W\($0)") }

    @Test func theChosenWorkspaceFirstThenTheNewestOthers() {
        #expect(PCModel.recentSources(twelve, chosen: 3).map(\.id) == [3, 12, 11, 10, 9, 8, 7, 6])
        #expect(PCModel.recentSources(twelve, chosen: nil).map(\.id) == [12, 11, 10, 9, 8, 7, 6, 5])
        #expect(PCModel.recentSources(Array(twelve.prefix(3)), chosen: 2).map(\.id) == [2, 3, 1])
        #expect(PCModel.recentSources([], chosen: 1).isEmpty)
    }

    @Test func aChatInANewerWorkspaceIsListed() async {
        let service = FakeChat()
        service.workspaceList = twelve
        service.chatsOf = [12: [ChatSummary(id: 120, title: "Hallo", createdAt: "2026-12-16T10:00:00")],
                           1: [ChatSummary(id: 10, title: "Old", createdAt: "2026-12-01T10:00:00")]]
        let pc = model(service)
        await pc.refresh()
        #expect(pc.recent.map(\.chat.title).first == "Hallo")
        #expect(pc.recent.first?.workspace.id == 12)
        #expect(Set(service.chatsAsked).count <= 8)
    }

    @Test func choosingAWorkspaceThatWasNotReadReadsIt() async {
        let service = FakeChat()
        service.workspaceList = twelve
        service.chatsOf = [2: [ChatSummary(id: 20, title: "Test PR669 offline", createdAt: "2026-12-16T09:00:00")]]
        let pc = model(service)
        pc.workspaceID = 12
        await pc.refresh()
        #expect(!service.chatsAsked.contains(2) && pc.recent.isEmpty)
        pc.workspaceID = 2
        await pc.chosenWorkspaceChanged()
        #expect(service.chatsAsked.contains(2))
        #expect(pc.recent.map(\.chat.title) == ["Test PR669 offline"])
        // one already read is not read again
        let asked = service.chatsAsked.count
        pc.workspaceID = 12
        await pc.chosenWorkspaceChanged()
        #expect(service.chatsAsked.count == asked)
    }

    private func model(_ service: FakeChat) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: ["192.168.0.2"], port: 1, fingerprint: "f", deviceID: "d"),
                service: service, prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }
}
