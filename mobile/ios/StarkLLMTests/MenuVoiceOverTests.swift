import SwiftUI
import Testing
import UIKit
@testable import StarkLLM

/// Deleting a chat in the menu is behind a long press. VoiceOver gets it as an action of the row; a UI test cannot see
/// those actions.
@MainActor
@Suite(.enabled(if: MenuVoiceOverTests.switchAccessibility != nil, "this iOS has no _AXSSetAutomationEnabled: check the menu with VoiceOver by hand"))
struct MenuVoiceOverTests {
    /// Private system function, in this test target only: SwiftUI builds its accessibility elements only while it is on.
    nonisolated static let switchAccessibility: (@convention(c) (Int32) -> Void)? = {
        guard let library = dlopen("/usr/lib/libAccessibility.dylib", RTLD_NOW), let symbol = dlsym(library, "_AXSSetAutomationEnabled") else { return nil }
        return unsafeBitCast(symbol, to: (@convention(c) (Int32) -> Void).self)
    }()

    init() { Self.switchAccessibility?(1) }

    private func elements(of object: NSObject) -> [NSObject] {
        var below = (object.accessibilityElements ?? []).compactMap { $0 as? NSObject }
        if below.isEmpty, object.accessibilityElementCount() != NSNotFound {
            below = (0..<object.accessibilityElementCount()).compactMap { object.accessibilityElement(at: $0) as? NSObject }
        }
        if let view = object as? UIView { below += view.subviews }
        return [object] + below.flatMap { elements(of: $0) }
    }

    @Test func aChatCanBeDeletedWithVoiceOver() async throws {
        let pc = PCModel(pc: DemoChatService.pc, service: DemoChatService(), prefs: UserDefaults(suiteName: "menu-voiceover") ?? .standard)
        await pc.refresh()
        let workspace = try #require(pc.workspace)
        await pc.loadChats(workspace)
        let chat = try #require(pc.chats[workspace.id]?.first)
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.frame = CGRect(x: 0, y: 0, width: 340, height: 800)
        window.rootViewController = UIHostingController(rootView: SideMenu(pc: pc, pcs: [], current: nil, go: { _ in }, select: { _ in }, add: {}))
        window.isHidden = false
        defer { window.isHidden = true }
        var actions: [String] = []
        for _ in 0..<20 where actions.isEmpty {
            try await Task.sleep(for: .milliseconds(200))
            let row = elements(of: window).first { $0.accessibilityLabel == chat.title }
            actions = (row?.accessibilityCustomActions ?? []).map(\.name)
        }
        #expect(actions.filter { $0 == String(localized: "delete_chat") }.count == 1, "\(actions)")
    }
}
