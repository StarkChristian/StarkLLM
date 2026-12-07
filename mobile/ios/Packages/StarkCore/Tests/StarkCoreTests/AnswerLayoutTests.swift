import Foundation
import Testing
@testable import StarkCore

/// An answer's blocks get their directions and their runs of the other direction isolated, as on the desktop.
/// Persian is written as \u escapes: only the string catalogs hold Arabic script (scripts/check-languages.py).
struct AnswerLayoutTests {
    // Persian: "how", "works", "install (it)", "open (it)", "file", "steps", "for running ... you need"
    let how = "\u{0686}\u{0637}\u{0648}\u{0631}"
    let works = "\u{06a9}\u{0627}\u{0631} \u{0645}\u{06cc}\u{200c}\u{06a9}\u{0646}\u{062f}"
    let install = "\u{0631}\u{0627} \u{0646}\u{0635}\u{0628} \u{06a9}\u{0646}\u{06cc}\u{062f}"
    let open = "\u{0631}\u{0627} \u{0628}\u{0627}\u{0632} \u{06a9}\u{0646}\u{06cc}\u{062f}"
    let file = "\u{0641}\u{0627}\u{06cc}\u{0644}"
    let steps = "\u{0645}\u{0631}\u{0627}\u{062d}\u{0644} \u{0646}\u{0635}\u{0628}"
    let need = "\u{0628}\u{0647} \u{062d}\u{062f}\u{0627}\u{0642}\u{0644} \u{0646}\u{06cc}\u{0627}\u{0632} \u{062f}\u{0627}\u{0631}\u{06cc}\u{062f}"

    @Test func aPersianAnswerThatStartsWithALatinNameIsRightToLeftInAnEnglishApp() {
        let text = "## StarkLLM \(how) \(works)\u{061f}\n\n\(steps):\n\n1. Docker Desktop 4.36 \(install).\n2. \(file) `docker-compose.yml` \(open).\n3. Run the installer as an administrator on this computer."
        let (answer, blocks) = AnswerLayout.layout(parseMarkdown(text), ui: .ltr)
        #expect(answer == .rtl)
        #expect(blocks.map(\.direction) == [.rtl, .rtl, .rtl, .rtl, .ltr])
        // the list reads right to left (two of three items): its markers stand at the right, also the English item's
        #expect(blocks.map(\.list) == [nil, nil, .rtl, .rtl, .rtl])
    }

    @Test func anEnglishAnswerInAPersianAppIsLeftToRight() {
        let text = "The letter asks you to pay the amount by the end of the month.\n\n- It names the account.\n- It names the date."
        let (answer, blocks) = AnswerLayout.layout(parseMarkdown(text), ui: .rtl)
        #expect(answer == .ltr && blocks.allSatisfy { $0.direction == .ltr } && blocks.compactMap(\.list) == [.ltr, .ltr])
    }

    @Test func latinTermsWithDigitsAreIsolatedInPersianText() {
        let s = "\(need) Windows 11 \(need) 16 GB RAM."
        let out = AnswerLayout.isolated(s, block: .rtl)
        #expect(out.contains("\u{2066}Windows 11\u{2069}") && out.contains("\u{2066}16 GB RAM\u{2069}"))
        #expect(AnswerLayout.plain(out) == s)
        // in left-to-right text the Persian words are isolated instead
        #expect(AnswerLayout.isolated("Open \(file) now", block: .ltr) == "Open \u{2067}\(file)\u{2069} now")
    }

    @Test func aShortForeignBlockKeepsTheAnswersSide() {
        let text = "\(need) \(install) \(need).\n\nThank you!"
        let (answer, blocks) = AnswerLayout.layout(parseMarkdown(text), ui: .rtl)
        #expect(answer == .rtl && blocks[1].direction == .rtl && blocks[1].inner == .ltr)
    }

    @Test func persianInCodeKeepsTheCodesOrder() {
        let code = "print(\"\(file):\", 2 + 2)"
        #expect(AnswerLayout.isolatedCode(code) == "print(\"\u{2067}\(file)\u{2069}:\", 2 + 2)")
        let (_, blocks) = AnswerLayout.layout(parseMarkdown("```\n\(code)\n```"), ui: .rtl)
        #expect(blocks.map(\.direction) == [.ltr])
    }

    @Test func inlineCodeDoesNotDecide() {
        #expect(AnswerLayout.plainText(.paragraph("\(file) `settings.json` \(open)")) == "\(file)   \(open)")
    }

    @Test func aTableReadsInTheDirectionOfMostOfItsCellsAndEveryCellInItsOwn() {
        let text = "| \(steps) | Docker |\n|---|---|\n| \(file) \(open) \(works) | 9.3 GB |\n| \(how) \(install) \(works) | \(need) |"
        let (answer, blocks) = AnswerLayout.layout(parseMarkdown(text), ui: .ltr)
        // the cells vote: the Persian ones are the long ones
        #expect(answer == .rtl)
        #expect(blocks.count == 1 && blocks[0].direction == .rtl)
        // "Docker" and "9.3 GB" keep the table's side, isolated as left to right
        #expect(blocks[0].cells.map { $0.map(\.direction) } == [[.rtl, .rtl], [.rtl, .rtl], [.rtl, .rtl]])
        #expect(blocks[0].cells[0][1].inner == .ltr && blocks[0].cells[1][1].inner == .ltr && blocks[0].cells[1][0].inner == nil)
    }

    @Test func anEnglishTableInAPersianAppIsLeftToRight() {
        let text = "| Name | Size |\n|---|---|\n| The installer for this computer | 9.3 GB |"
        let (_, blocks) = AnswerLayout.layout(parseMarkdown(text), ui: .rtl)
        #expect(blocks.map(\.direction) == [.ltr] && blocks[0].cells.flatMap { $0 }.allSatisfy { $0.direction == .ltr })
    }
}
