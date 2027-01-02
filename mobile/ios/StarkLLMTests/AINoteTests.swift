import StarkCore
import SwiftUI
import Testing
@testable import StarkLLM

/// The note under the question field that says the user talks to an AI (EU AI Act, Article 50)
@MainActor @Suite(.serialized) struct AINoteTests {
    /// the word for AI in each language; Arabic script and Cyrillic from code points (scripts/check-languages.py)
    static let words = ["en": "AI", "de": "KI", "es": "IA", "fr": "IA", "it": "IA", "pt": "IA", "tr": "yapay zek", "ja": "AI", "zh-Hans": "AI", "hi": "AI", "id": "AI", "ru": "\u{418}\u{418}",
                        "ar": "\u{630}\u{643}\u{627}\u{621} \u{627}\u{635}\u{637}\u{646}\u{627}\u{639}\u{64A}",
                        "fa": "\u{647}\u{648}\u{634} \u{645}\u{635}\u{646}\u{648}\u{639}\u{6CC}"]

    /// read from the catalog itself: Portuguese, Russian, Hindi and Indonesian are in it but not in the app yet
    @Test func everyLanguageNamesTheAI() throws {
        let file = URL(filePath: #filePath).deletingLastPathComponent().appending(path: "../StarkLLM/Resources/Localizable.xcstrings").standardized
        let catalog = try #require(JSONSerialization.jsonObject(with: Data(contentsOf: file)) as? [String: Any])
        let entry = try #require((catalog["strings"] as? [String: Any])?["ai_note"] as? [String: Any])
        let texts = try #require(entry["localizations"] as? [String: [String: [String: String]]])
        #expect(Self.words.count == 14)
        for (language, word) in Self.words {
            let text = try #require(texts[language]?["stringUnit"]?["value"], "\(language) is missing")
            #expect(text.contains(word), "\(language): \(text)")
        }
    }

    /// every language of the app shows its own text, not the English one
    @Test(arguments: LocalizationTests.languages)
    func theAppHasTheNote(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        let text = bundle.localizedString(forKey: "ai_note", value: nil, table: nil)
        let word = try #require(Self.words[language])
        #expect(text.contains(word), "\(language): \(text)")
    }

    /// never cut: the note has the height its text needs, on the smallest iPhone and in landscape, with every text size
    @Test(arguments: LocalizationTests.languages, [DynamicTypeSize.large, .accessibility5])
    func theNoteIsWhole(language: String, size: DynamicTypeSize) {
        for (width, height) in [(CGFloat(320), UserInterfaceSizeClass.regular), (426, .compact)] {
            func high(_ offered: CGFloat) -> CGFloat {
                UIHostingController(rootView: AINote().environment(\.locale, Locale(identifier: language)).environment(\.verticalSizeClass, height)
                    .dynamicTypeSize(size)).sizeThatFits(in: CGSize(width: width, height: offered)).height
            }
            #expect(high(10) == high(2000) && high(2000) > 10, "\(language), \(width)")
            // and it leaves room for the chat
            #expect(high(2000) <= (height == .compact ? 50 : 150), "\(language), \(width): \(high(2000))")
        }
    }

    /// VoiceOver says the note with the field
    @Test func theFieldSaysTheNote() async throws {
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: FakeChat(),
                         prefs: UserDefaults(suiteName: UUID().uuidString)!)
        let window = UIWindow(windowScene: scene)
        window.rootViewController = UIHostingController(rootView: InputBar(pc: pc, workspace: nil, text: .constant(""), answering: false, send: {}, stop: {}))
        window.isHidden = false
        defer { window.isHidden = true }
        // from the window down, as VoiceOver asks: the system fills a field's hint in only then
        func elements(_ o: NSObject) -> [NSObject] {
            let inside = o.accessibilityElements?.compactMap { $0 as? NSObject } ?? (o as? UIView)?.subviews ?? []
            return (o.isAccessibilityElement ? [o] : []) + inside.flatMap(elements)
        }
        let note = String(localized: "ai_note")
        var said: [NSObject] = [], field: NSObject?
        // among many other tests the first answers can still be empty
        for _ in 0..<50 where field?.accessibilityHint == nil {
            try await Task.sleep(for: .milliseconds(200))
            said = elements(window)
            field = said.first { $0 is UITextView || $0 is UITextField }
        }
        #expect(field?.accessibilityHint == note, "\(said.count) elements, field \(field == nil ? "missing" : "there"), hint \(field?.accessibilityHint ?? "none")")
        // who has turned the hints off still finds the note, after the field
        #expect(said.last?.accessibilityLabel == note)
    }
}
