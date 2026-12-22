import Testing
@testable import StarkCore

struct TableTests {
    @Test func aTable() {
        let text = "Costs:\n| Item | Price |  Due |\n|:--|--:|:-:|\n| Power | **52** | a \\| b |\n| Water |\n| 1 | 2 | 3 | 4 |\nAfter"
        #expect(parseMarkdown(text) == [
            .paragraph("Costs:"),
            .table(header: ["Item", "Price", "Due"], columns: [.start, .end, .center],
                   rows: [["Power", "**52**", "a | b"], ["Water", "", ""], ["1", "2", "3"]]),
            .paragraph("After"),
        ])
    }

    @Test func withoutOuterBars() {
        #expect(parseMarkdown("a | b\n--- | ---\n1 | 2") == [.table(header: ["a", "b"], columns: [.start, .start], rows: [["1", "2"]])])
        #expect(parseMarkdown("| a |\n|---|\n| 1 |") == [.table(header: ["a"], columns: [.start], rows: [["1"]])])
    }

    @Test func notATable() {
        for text in ["a | b", "a | b\nc | d", "| a | b |\n|---|", "x\n---", "| a |\n| :x: |", "| a |\n|::--|"] {
            #expect(!parseMarkdown(text).contains { if case .table = $0 { true } else { false } }, "\(text)")
        }
        #expect(parseMarkdown("```\n| a |\n|---|\n```") == [.code("| a |\n|---|")])
        // while it streams in
        #expect(parseMarkdown("| a | b |\n|--") == [.paragraph("| a | b | |--")])
        #expect(parseMarkdown("| a | b |\n|---|---|") == [.table(header: ["a", "b"], columns: [.start, .start], rows: [])])
    }

    @Test func nothingIsLostInOddTables() {
        for text in ["||\n|-|", "|\n|-|", "| \\\n|-|\n|\\", "|a|\n|-|\n|||", "a|b\n-|-\n\\|x"] { _ = parseMarkdown(text) }
    }
}
