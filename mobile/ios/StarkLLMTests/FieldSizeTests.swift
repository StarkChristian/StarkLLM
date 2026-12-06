import StarkCore
import SwiftUI
import Testing
@testable import StarkLLM

/// The question field after the text size is changed while the app is open
@MainActor @Suite(.serialized) struct FieldSizeTests {
    @Test(arguments: [(UIContentSizeCategory.accessibilityExtraExtraExtraLarge, UIContentSizeCategory.large), (.large, .accessibilityExtraExtraExtraLarge)])
    func theEmptyFieldIsOneLineAfterTheTextSizeChanges(from: UIContentSizeCategory, to: UIContentSizeCategory) async throws {
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: FakeChat(),
                         prefs: UserDefaults(suiteName: UUID().uuidString)!)
        func bar(_ category: UIContentSizeCategory) async throws -> (UIWindow, UIHostingController<AnyView>) {
            let window = UIWindow(windowScene: scene)
            window.frame = CGRect(x: 0, y: 0, width: 390, height: 844)
            let host = UIHostingController(rootView: AnyView(VStack { Spacer(); InputBar(pc: pc, workspace: nil, text: .constant(""), answering: false, send: {}, stop: {}) }))
            host.traitOverrides.preferredContentSizeCategory = category
            window.rootViewController = host
            window.isHidden = false
            try await Task.sleep(for: .milliseconds(600))
            return (window, host)
        }
        func fieldHeight(_ window: UIWindow) -> CGFloat {
            func fields(_ v: UIView) -> [UIView] { (v is UITextView || v is UITextField ? [v] : []) + v.subviews.flatMap(fields) }
            return fields(window).map(\.frame.height).max() ?? 0
        }
        let (fresh, _) = try await bar(to)
        let one = fieldHeight(fresh)
        fresh.isHidden = true
        // started with one text size, then changed while open: as high as a field opened with the new size
        let (window, host) = try await bar(from)
        host.traitOverrides.preferredContentSizeCategory = to
        try await Task.sleep(for: .milliseconds(800))
        let after = fieldHeight(window)
        window.isHidden = true
        #expect(one > 0 && abs(after - one) < 2)
    }
}
