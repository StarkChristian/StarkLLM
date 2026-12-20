import StarkCore
import SwiftUI
import Testing
import Vision
@testable import StarkLLM

/// The hint of the empty question field can be read to its end, also with large text (it was cut: "Fragen S…").
/// The words are read from a picture of the field, as the user sees them.
@MainActor @Suite(.serialized) struct FieldHintTests {
    @Test(arguments: [("de", "Dokumente"), ("en", "documents"), ("fr", "documents"), ("es", "documentos")],
          [UIContentSizeCategory.large, .extraExtraExtraLarge, .accessibilityExtraExtraExtraLarge])
    func theHintIsNotCut(language: (String, String), category: UIContentSizeCategory) async throws {
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: FakeChat(),
                         prefs: UserDefaults(suiteName: UUID().uuidString)!)
        let window = UIWindow(windowScene: scene)
        window.frame = CGRect(x: 0, y: 0, width: 375, height: 600)
        let host = UIHostingController(rootView: AnyView(InputBar(pc: pc, workspace: nil, text: .constant(""), answering: false, send: {}, stop: {})
            .environment(\.locale, Locale(identifier: language.0))))
        host.traitOverrides.preferredContentSizeCategory = category
        window.rootViewController = host
        window.isHidden = false
        defer { window.isHidden = true }
        // on a busy Mac the first pictures can still be empty; and the reader finds nothing in some pictures with a clear
        // text (Spanish on iOS 27.3), but does when they are cropped a little differently
        var words = ""
        for attempt in 0..<20 {
            try await Task.sleep(for: .milliseconds(500))
            let picture = UIGraphicsImageRenderer(bounds: window.bounds.insetBy(dx: 0, dy: CGFloat(attempt * 12))).image { _ in window.drawHierarchy(in: window.bounds, afterScreenUpdates: true) }
            let read = VNRecognizeTextRequest()
            read.recognitionLanguages = [language.0 == "en" ? "en-US" : "\(language.0)-\(language.0.uppercased())"]
            read.usesLanguageCorrection = false
            try VNImageRequestHandler(cgImage: #require(picture.cgImage)).perform([read])
            words = (read.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " ")
            if words.contains(language.1) { break }
        }
        #expect(words.contains(language.1), "read: \(words)")
    }
}
