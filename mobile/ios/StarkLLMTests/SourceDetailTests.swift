import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// A source's place and how it was read are joined with the language's own list separator
@MainActor struct SourceDetailTests {
    @Test func separatorOfTheLanguage() {
        let text = AnswerView.readable("letter.pdf (Page 2 (OCR))")
        let lang = Bundle.main.preferredLocalizations.first ?? "en"
        if ["ar", "fa"].contains(lang) {
            #expect(text.contains("\u{060C} "))
            #expect(!text.contains(", "))
        } else if lang == "en" {
            #expect(Bidi.plain(text) == "letter.pdf · Page 2, read from the image")
        }
    }

    @Test func oneDetailHasNoSeparator() {
        let text = AnswerView.readable("letter.pdf (Page 2)")
        #expect(!text.contains(",") && !text.contains("\u{060C}"))
    }
}
