import Foundation

/// An answer's blocks with their directions, and the text of a block with the runs of the other direction isolated:
/// what the desktop's markdown-it rule `answerDirections` (frontend/src/utils/answerBidi.js) does to its HTML, for
/// SwiftUI. There is no <bdi> in a Text: a run is isolated with the Unicode isolate characters (LRI or RLI ... PDI),
/// which CoreText honours and which are not seen or spoken.
public struct LaidOutBlock: Equatable, Sendable {
    public let block: MarkdownBlock
    /// the direction the block reads in (a code block or a rule: left to right)
    public let direction: TextDirection
    /// set when the block keeps the answer's side but holds only one or two words of the other direction
    public let inner: TextDirection?
    /// a list item: the direction of its list (most of its items), which decides the side of the marker
    public let list: TextDirection?
    /// a table: every cell's direction, the header's row first (the table itself reads in the direction of most of them)
    public var cells: [[LaidOutCell]] = []
}

/// A table cell's direction, as a block's
public struct LaidOutCell: Equatable, Sendable {
    public let direction: TextDirection
    public let inner: TextDirection?
}

public enum AnswerLayout {
    public static let lri = "\u{2066}", rli = "\u{2067}", pdi = "\u{2069}"

    /// The answer's main direction and every block's, in an app of the direction `ui`
    public static func layout(_ blocks: [MarkdownBlock], ui: TextDirection) -> (answer: TextDirection, blocks: [LaidOutBlock]) {
        let texts = blocks.map(plainText)
        // a table votes with its cells, as answerBidi.js does
        let votes = zip(blocks, texts).flatMap { block, text in
            if case .table(let header, _, let rows) = block { return ([header] + rows).flatMap { $0.map(cellText) } }
            return [text]
        }
        let answer = AnswerDirection.answer(votes.filter { !$0.isEmpty }, ui: ui)
        var out: [LaidOutBlock] = []
        var list: [Int] = [] // the items of the current list
        func closeList() {
            guard !list.isEmpty else { return }
            let dirs = list.map { out[$0].direction }
            let dir = majority(dirs, else: answer)
            for i in list { out[i] = LaidOutBlock(block: out[i].block, direction: out[i].direction, inner: out[i].inner, list: dir) }
            list = []
        }
        for (block, text) in zip(blocks, texts) {
            switch block {
            case .code, .rule:
                closeList()
                out.append(LaidOutBlock(block: block, direction: .ltr, inner: nil, list: nil))
            case .table(let header, _, let rows):
                closeList()
                let cells = ([header] + rows).map { row in
                    row.map { cell in
                        let b = AnswerDirection.block(cellText(cell), answer: answer)
                        return LaidOutCell(direction: b.direction, inner: b.inner)
                    }
                }
                out.append(LaidOutBlock(block: block, direction: majority(cells.flatMap { $0.map(\.direction) }, else: answer),
                                        inner: nil, list: nil, cells: cells))
            default:
                let b = AnswerDirection.block(text, answer: answer)
                if case .item = block { list.append(out.count) } else { closeList() }
                out.append(LaidOutBlock(block: block, direction: b.direction, inner: b.inner, list: nil))
            }
        }
        closeList()
        return (answer, out)
    }

    /// most of the directions; a tie: the first one's (answerBidi.js majority)
    static func majority(_ dirs: [TextDirection], else fallback: TextDirection) -> TextDirection {
        let rtl = dirs.filter { $0 == .rtl }.count, ltr = dirs.count - rtl
        return rtl > ltr ? .rtl : ltr > rtl ? .ltr : dirs.first ?? fallback
    }

    /// The words of a table cell as the reader sees them
    public static func cellText(_ cell: String) -> String {
        plainText(.paragraph(cell))
    }

    /// The words of a block as the reader sees them: no marks, inline code as a space (answerBidi.js plainText)
    public static func plainText(_ block: MarkdownBlock) -> String {
        switch block {
        case .heading(_, let text), .paragraph(let text), .item(_, let text, _), .quote(let text):
            parseInline(text).map { $0.code ? " " : $0.text }.joined()
        case .code, .rule, .table:
            "" // a table's words are its cells' (cellText)
        }
    }

    /// A piece of plain text in a block of the direction `block`, with its runs of the other direction isolated
    public static func isolated(_ text: String, block: TextDirection) -> String {
        let runs = AnswerDirection.isolatedRuns(text, block: block)
        guard !runs.isEmpty else { return text }
        let u = Array(text.utf16)
        var out: [UInt16] = []
        var at = 0
        for r in runs {
            out += u[at..<r.start]
            out += Array((r.direction == .rtl ? rli : lri).utf16)
            out += u[r.start..<r.end]
            out += Array(pdi.utf16)
            at = r.end
        }
        out += u[at...]
        return String(decoding: out, as: UTF16.self)
    }

    /// The whole text isolated in one direction (inline code; a block of one or two foreign words)
    public static func wrapped(_ text: String, _ direction: TextDirection) -> String {
        (direction == .rtl ? rli : lri) + text + pdi
    }

    static let rtlInCode = JSRegex("[" + AnswerDirection.rtl + "][" + AnswerDirection.rtl + #"\u200c\u200d]*(?:[ \u00a0]+["#
        + AnswerDirection.rtl + "][" + AnswerDirection.rtl + #"\u200c\u200d]*)*"#)

    /// Code is left to right, but Arabic or Persian text in it would take the numbers and signs after it into its
    /// own run: every such run is isolated, so the code keeps the order it was written in (answerBidi.js
    /// isolateRtlInCode)
    public static func isolatedCode(_ text: String) -> String {
        let ns = text as NSString
        var out = ""
        var at = 0
        for m in rtlInCode.matches(text) {
            out += ns.substring(with: NSRange(location: at, length: m.range.location - at))
            out += rli + ns.substring(with: m.range) + pdi
            at = m.range.location + m.range.length
        }
        return out + ns.substring(from: at)
    }

    /// The text without isolate characters (for copying)
    public static func plain(_ text: String) -> String {
        text.unicodeScalars.contains { (0x2066...0x2069).contains($0.value) }
            ? String(String.UnicodeScalarView(text.unicodeScalars.filter { !(0x2066...0x2069).contains($0.value) }))
            : text
    }
}
