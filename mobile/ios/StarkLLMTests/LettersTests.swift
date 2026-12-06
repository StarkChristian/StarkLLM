import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// The new documents on Home
@MainActor
struct LettersTests {
    @Test func theDocumentsAndTheirCountAreRead() async {
        let service = FakeChat()
        let pc = model(service)
        await pc.refresh()
        #expect(pc.home?.recent.map(\.warning) == [.scam, .check, nil] && pc.inboxCount == 3)
    }

    @Test func aPcThatServesNone() async {
        let service = FakeChat()
        service.homeFails = true
        let pc = model(service)
        await pc.refresh()
        #expect(pc.home == nil && pc.inboxCount == nil && pc.notice == nil && pc.workspaces != nil)
    }

    @Test func everyKindAndTagHasItsText() {
        for kind in letterKinds {
            let text = NewDocumentsSection.kind(kind)
            #expect(text != nil && text != "kind_\(kind)", "\(kind)")
        }
        #expect(NewDocumentsSection.kind("hologram") == nil && NewDocumentsSection.kind(nil) == nil)
        for w in [LetterWarning.scam, .check] {
            for key in [WarningTag.title(w), WarningTag.hint(w)] {
                #expect(String(localized: String.LocalizationValue(key)) != key)
            }
        }
        #expect(WarningTag.title(.scam) == "tag_scam" && WarningTag.hint(.check) == "tag_check_hint")
        #expect(L.format("inbox_new_ios", 3).contains("3") || Locale.current.language.languageCode?.identifier == "fa")
        #expect(!L.format("inbox_new_ios", 3).contains("%"))
    }

    /// nothing of the new documents goes to the widget, with or without the app lock
    @Test func nothingOfItInTheWidget() async throws {
        let file = WidgetFile(url: FileManager.default.temporaryDirectory.appendingPathComponent("\(UUID().uuidString).json"))
        for locked in [true, false] {
            let feed = WidgetFeed(file: file) {}
            let pc = model(FakeChat())
            pc.onDeadlines = { feed.update($0, locked: locked) }
            await pc.refresh()
            #expect(pc.home?.recent.isEmpty == false)
            let raw = try String(contentsOf: try #require(file.url), encoding: .utf8)
            for word in ["Debt", "Eaux", "148.90", "suspicious", "scam"] { #expect(!raw.contains(word), "\(locked) \(word)") }
        }
    }

    private func model(_ service: FakeChat) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }
}
