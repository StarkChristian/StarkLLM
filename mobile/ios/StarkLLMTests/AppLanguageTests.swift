import Foundation
import Testing
@testable import StarkLLM

/// Settings > Language: the iPhone's own setting for this app
@MainActor struct AppLanguageTests {
    @Test func theLanguageIsNamedInItself() throws {
        let names = ["en": "English", "de": "Deutsch", "fr": "Fran\u{00E7}ais", "fa": "\u{0641}\u{0627}\u{0631}\u{0633}\u{06CC}", "ja": "\u{65E5}\u{672C}\u{8A9E}"]
        let code = Bundle.main.preferredLocalizations.first ?? "en"
        if let name = names[code] { #expect(SettingsView.languageName == name) }
        #expect(!SettingsView.languageName.isEmpty)
    }

    @Test func theIphoneOffersTheLanguageAlsoWhenItHasOnlyOne() {
        #expect(Bundle.main.object(forInfoDictionaryKey: "UIPrefersShowingLanguageSettings") as? Bool == true)
    }
}
