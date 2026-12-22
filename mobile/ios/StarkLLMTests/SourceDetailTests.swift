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

    @Test func noPlaceIsShownInThePcsEnglishWord() {
        for (label, word, name) in [("a.pptx (Slide 3)", "Slide", ""), ("a.xlsx (Sheet 'Miete' (chunk 2))", "Sheet", "Miete"),
                                    ("a.docx (Section: 'Miete' (chunk 1))", "Section", "Miete"), ("a.epub (Chapter: 'Miete')", "Chapter", "Miete")] {
            let text = AnswerView.readable(label)
            #expect(text.contains(name.isEmpty ? L.number("3") : name) && !text.contains("chunk") && !text.contains("'"))
            if !["en", "fr"].contains(Bundle.main.preferredLocalizations.first ?? "en") { #expect(!text.contains(word), "\(text)") }
        }
    }

    @Test func oneDetailHasNoSeparator() {
        let text = AnswerView.readable("letter.pdf (Page 2)")
        #expect(!text.contains(",") && !text.contains("\u{060C}"))
    }
}
