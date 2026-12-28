import Foundation
import Testing
@testable import StarkLLM

/// Every UI language of StarkLLM is in the app, and every text of the catalog is there in each of them.
struct LocalizationTests {
    static let languages = ["en", "de", "es", "fr", "it", "tr", "ar", "fa", "zh-Hans", "ja"]
    /// every text of the catalog (its English table), so a new text is checked without listing it here
    static let keys: [String] = {
        guard let url = Bundle.main.url(forResource: "Localizable", withExtension: "strings", subdirectory: nil, localization: "en"),
              let table = NSDictionary(contentsOf: url) as? [String: Any] else { return [] }
        return table.keys.sorted()
    }()

    @Test func theCatalogHasTheTexts() {
        #expect(Self.keys.count >= 30)
        #expect(Self.keys.contains("pair_title") && Self.keys.contains("error_wrong_pc_ios"))
    }

    @Test(arguments: languages)
    func infoPlistTexts(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for key in ["NSCameraUsageDescription", "NSLocalNetworkUsageDescription", "NSMicrophoneUsageDescription",
                    "NSFaceIDUsageDescription"] {
            let text = bundle.localizedString(forKey: key, value: "\u{0}missing", table: "InfoPlist")
            #expect(text != "\u{0}missing" && text != key && !text.isEmpty, "\(language): \(key)")
        }
    }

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

    /// iPhone and iPad: no text says "phone", except the name of the place on the PC ("Settings > Phone")
    @Test(arguments: languages)
    func textsAreDeviceNeutral(language: String) throws {
        // Arabic script from code points (scripts/check-languages.py)
        let words = ["en": ["phone"], "de": ["telefon", "handy"], "es": ["tel\u{e9}fono"], "fr": ["t\u{e9}l\u{e9}phone"],
                     "it": ["telefon"], "tr": ["telefon"], "ar": ["\u{647}\u{627}\u{62a}\u{641}", "\u{647}\u{648}\u{627}\u{62a}\u{641}"],
                     "fa": ["\u{6af}\u{648}\u{634}\u{6cc}", "\u{62a}\u{644}\u{641}\u{646}"], "zh-Hans": ["\u{624b}\u{673a}"],
                     "ja": ["\u{30b9}\u{30de}\u{30fc}\u{30c8}\u{30d5}\u{30a9}\u{30f3}"]]
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for key in Self.keys {
            // the microphone is no phone; "> Phone" is the PC's own menu
            let text = bundle.localizedString(forKey: key, value: nil, table: nil).lowercased()
                .replacing("microphone", with: "").replacing(#/>\s*\w+/#, with: "")
            for word in try #require(words[language]) { #expect(!text.contains(word), "\(language) \(key): \(text)") }
        }
    }

    /// "StarkLLM 2.7.0": iOS isolates the inserted number, so the name must be in the same left-to-right part
    @Test(arguments: ["ar", "fa"])
    func aNameAndItsNumberStayTogether(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for key in Self.keys {
            let text = bundle.localizedString(forKey: key, value: nil, table: nil)
            #expect(!text.contains("StarkLLM %1$@") || text.contains("\u{2066}StarkLLM %1$@\u{2069}"), "\(language): \(key)")
        }
        #expect(bundle.localizedString(forKey: "pc_version", value: nil, table: nil).contains("\u{2066}StarkLLM %1$@\u{2069}"))
    }

    @Test func addressesKeepTheirOrder() {
        #expect(L.addresses(["10.0.0.5", "10.0.0.6"], language: "de") == "10.0.0.5, 10.0.0.6")
        #expect(L.addresses(["10.0.0.5", "10.0.0.6"], language: "fa") == "\u{200F}\u{2066}10.0.0.5\u{2069}\u{60C} \u{2066}10.0.0.6\u{2069}")
    }

    @Test func datesInFileNamesKeepTheirOrder() {
        #expect(L.fileName("\u{639}\u{6A9}\u{633}-2026-12-01-081500.jpg") == "\u{639}\u{6A9}\u{633}-\u{200E}2026-12-01-081500.jpg")
        #expect(L.fileName("\u{635}\u{648}\u{631}\u{629}_2026.jpg") == "\u{635}\u{648}\u{631}\u{629}_\u{200E}2026.jpg")
        for name in ["Foto-2026-12-01.jpg", "2026-12-01.pdf", "letter.pdf", ""] { #expect(L.fileName(name) == name) }
    }

    @Test(arguments: languages)
    func theTextWithoutTheAddresses(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let full = try #require(Bundle(path: path)).localizedString(forKey: "confirm_pair_body", value: nil, table: nil)
        let text = L.withoutAddresses(full)
        #expect(full.contains("%1$@") && !text.contains("%") && !text.contains(where: { "()\u{FF08}\u{FF09}".contains($0) }) && !text.contains("  "), "\(text)")
    }

    /// true with VoiceOver too, where nothing is held
    @Test(arguments: languages)
    func theMicrophoneTextSaysRecording(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let text = try #require(Bundle(path: path)).localizedString(forKey: "NSMicrophoneUsageDescription", value: nil, table: "InfoPlist").lowercased()
        let held = ["en": "hold", "de": "halten", "es": "mantiene", "fr": "maintenez", "it": "tenete", "tr": "bas\u{131}l\u{131}",
                    "ar": "\u{627}\u{644}\u{645}\u{637}\u{648}\u{651}\u{644}", "fa": "\u{646}\u{6AF}\u{647}", "zh-Hans": "\u{6309}\u{4F4F}", "ja": "\u{62BC}\u{3057}\u{3066}"]
        #expect(!text.contains(try #require(held[language])), "\(text)")
    }

    @Test func numbersOfThePcAreInTheDigitsOfTheLanguage() {
        #expect(L.number("12", locale: Locale(identifier: "fa")) == "\u{6F1}\u{6F2}")
        #expect(L.number("1200", locale: Locale(identifier: "de")) == "1200" && L.number("2-3", locale: Locale(identifier: "fa")) == "2-3")
    }

    @Test func theNumberOfAWorkspaceIsWrittenLikeTheOtherNumbers() {
        #expect(L.workspaceName("Workspace 13").contains(L.number("13")))
        #expect(L.workspaceName("Workspace Berlin") == "Workspace Berlin")
    }

    @Test func rightToLeftLanguages() {
        #expect(Locale.Language(identifier: "ar").characterDirection == .rightToLeft)
        #expect(Locale.Language(identifier: "fa").characterDirection == .rightToLeft)
    }
}
