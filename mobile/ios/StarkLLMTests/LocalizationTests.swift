import Foundation
import Testing

/// Every UI language of StarkLLM is in the app, and every text of the catalog is there in each of them.
struct LocalizationTests {
    static let languages = ["en", "de", "es", "fr", "it", "tr", "ar", "fa", "zh-Hans", "ja"]
    static let keys = [
        "nav_home", "nav_deadlines", "nav_this_pc", "nav_settings",
        "pair_title", "pair_subtitle", "pair_step1", "pair_step2", "pair_step3",
    ]

    @Test func theAppHasTheTenLanguages() {
        #expect(Set(Bundle.main.localizations).isSuperset(of: Self.languages))
    }

    @Test(arguments: languages)
    func everyTextIsThere(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"), "\(language).lproj is missing")
        let bundle = try #require(Bundle(path: path))
        for key in Self.keys {
            let text = bundle.localizedString(forKey: key, value: "\u{0}missing", table: nil)
            #expect(text != "\u{0}missing" && text != key && !text.isEmpty, "\(language): \(key)")
        }
    }

    /// iOS lays a paragraph out in the direction of its first letter: an Arabic or Persian text that starts with
    /// "StarkLLM" needs a right-to-left mark first (scripts/import-android-strings.py adds it).
    @Test(arguments: ["ar", "fa"])
    func rightToLeftTextsStartRightToLeft(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for key in Self.keys {
            let first = try #require(bundle.localizedString(forKey: key, value: nil, table: nil).unicodeScalars.first)
            let arabicScript = (0x0600...0x06FF).contains(first.value) || (0xFB50...0xFEFF).contains(first.value)
            #expect(first == "\u{200F}" || arabicScript, "\(language): \(key)")
        }
    }

    @Test func rightToLeftLanguages() {
        #expect(Locale.Language(identifier: "ar").characterDirection == .rightToLeft)
        #expect(Locale.Language(identifier: "fa").characterDirection == .rightToLeft)
    }
}
