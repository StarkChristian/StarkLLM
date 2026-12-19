import StarkCore
import SwiftUI
import Testing
import Vision
@testable import StarkLLM

/// The New chat button and the workspace under it, with the largest text: no text ends in "…". The words are read from a
/// picture, as the user sees them.
@MainActor @Suite(.serialized) struct LargeTextTests {
    @Test(arguments: [UIContentSizeCategory.large, .accessibilityLarge, .accessibilityExtraExtraExtraLarge])
    func theNewChatBarIsNotCut(category: UIContentSizeCategory) async throws {
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let pc = PCModel(pc: DemoChatService.pc, service: DemoChatService(), prefs: UserDefaults(suiteName: UUID().uuidString)!)
        await pc.refresh()
        let name = try #require(pc.workspace?.name)
        let window = UIWindow(windowScene: scene)
        window.frame = CGRect(x: 0, y: 0, width: 375, height: 700)
        let host = UIHostingController(rootView: VStack(alignment: .leading) { Spacer(); NewChatBar(pc: pc) { _ in } }.padding(12).background(.black))
        host.overrideUserInterfaceStyle = .dark
        host.traitOverrides.preferredContentSizeCategory = category
        window.rootViewController = host
        window.isHidden = false
        defer { window.isHidden = true }
        // on a busy Mac the first pictures can still be empty
        var words = ""
        for _ in 0..<20 {
            try await Task.sleep(for: .milliseconds(500))
            let picture = UIGraphicsImageRenderer(bounds: window.bounds).image { _ in window.drawHierarchy(in: window.bounds, afterScreenUpdates: true) }
            let read = VNRecognizeTextRequest()
            read.usesLanguageCorrection = false
            try VNImageRequestHandler(cgImage: #require(picture.cgImage)).perform([read])
            words = (read.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " ")
            if words.contains(name) { break }
        }
        #expect(words.contains(name) && !words.contains("...") && !words.contains("…"), "read: \(words)")
    }
}
