import Foundation
import StarkCore
import Testing

/// Pieces from the PC in a line of the app keep their own order in a right-to-left line
struct BidiTests {
    @Test func eachPieceIsIsolated() {
        #expect(Bidi.joined(["Eaux de Paris", "63,40 EUR"]) == "\u{2068}Eaux de Paris\u{2069} · \u{2068}63,40 EUR\u{2069}")
        #expect(Bidi.isolated("") == "" && Bidi.joined([]) == "")
        #expect(Bidi.plain(Bidi.joined(["a.pdf", "b"])) == "a.pdf · b")
        #expect(Bidi.plain("\u{200F}\u{2066}x\u{2069}") == "x")
    }

    @Test func aQuotationTakesTheMarksOfItsOwnDirection() {
        #expect(Bidi.quoted("within 14 days") == "\u{2068}\u{201C}within 14 days\u{201D}\u{2069}")
        let persian = "\u{0638}\u{0631}\u{0641} \u{06F1}\u{06F4} \u{0631}\u{0648}\u{0632}"
        #expect(Bidi.quoted(persian) == "\u{2068}\u{00AB}\(persian)\u{00BB}\u{2069}")
    }

    @Test func aDeadlineAndALetterLine() throws {
        let doc = try JSONDecoder().decode(RecentDocument.self, from: Data(#"{"id":2,"filename":"eaux.png","sender":"Eaux de Paris","letter_amount":"63,40 EUR"}"#.utf8))
        #expect(doc.summary(kind: "K", deadlines: [], locale: Locale(identifier: "de_DE")) == "\u{2068}Eaux de Paris\u{2069} · \u{2068}K\u{2069} · \u{2068}63,40\u{00A0}EUR\u{2069}")
    }
}
