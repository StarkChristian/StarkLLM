import Foundation

/// One block of an answer: the model writes Markdown (the PC's chat shows it formatted too). Android: `MarkdownParse.kt`.
public enum MarkdownBlock: Equatable, Sendable {
    case heading(level: Int, text: String)
    case paragraph(String)
    case item(marker: String, text: String, depth: Int)
    case code(String)
    case quote(String)
    /// every row has as many cells as the header
    case table(header: [String], columns: [ColumnSide], rows: [[String]])
    case rule
}

public enum ColumnSide: Equatable, Sendable { case start, center, end }

/// Splits Markdown into blocks; unfinished text (while the answer streams in) is fine.
public func parseMarkdown(_ text: String) -> [MarkdownBlock] {
    var out: [MarkdownBlock] = []
    var paragraph = ""
    func flush() {
        let p = paragraph.trimmingCharacters(in: .whitespacesAndNewlines)
        if !p.isEmpty { out.append(.paragraph(p)) }
        paragraph = ""
    }
    let lines = text.replacingOccurrences(of: "\r\n", with: "\n").components(separatedBy: "\n")
    var i = 0
    while i < lines.count {
        let line = lines[i]
        let trimmed = line.trimmingCharacters(in: .whitespaces)
        if trimmed.hasPrefix("```") {
            flush()
            var code: [String] = []
            i += 1
            while i < lines.count, !lines[i].trimmingCharacters(in: .whitespaces).hasPrefix("```") {
                code.append(lines[i])
                i += 1
            }
            while let last = code.last, last.trimmingCharacters(in: .whitespaces).isEmpty { code.removeLast() }
            out.append(.code(code.joined(separator: "\n")))
        } else if trimmed.isEmpty {
            flush()
        } else if trimmed.contains("|"), i + 1 < lines.count, let columns = tableColumns(lines[i + 1]),
                  case let header = tableCells(trimmed), header.count == columns.count {
            flush()
            i += 2
            var rows: [[String]] = []
            while i < lines.count, case let row = lines[i].trimmingCharacters(in: .whitespaces), row.contains("|") {
                let cells = tableCells(row).prefix(header.count)
                rows.append(cells + Array(repeating: "", count: header.count - cells.count))
                i += 1
            }
            out.append(.table(header: header, columns: columns, rows: rows))
            continue
        } else if isRule(line) {
            flush()
            out.append(.rule)
        } else if let h = heading(line) {
            flush()
            out.append(h)
        } else if let item = item(line) {
            flush()
            out.append(item)
        } else if trimmed.hasPrefix(">") {
            flush()
            out.append(.quote(trimmed.dropFirst().trimmingCharacters(in: .whitespaces)))
        } else {
            paragraph += paragraph.isEmpty ? trimmed : " " + trimmed
        }
        i += 1
    }
    flush()
    return out
}

// by hand, not with regular expressions: an answer is parsed again with every piece that streams in, and four of them
// for every line made a long answer stutter

/// three or more of the same - * _ with nothing but space between
private func isRule(_ line: String) -> Bool {
    var mark: Character?
    var count = 0
    for c in line where !c.isWhitespace {
        if mark == nil {
            guard c == "-" || c == "*" || c == "_" else { return false }
            mark = c
        } else if c != mark {
            return false
        }
        count += 1
    }
    return count >= 3
}

/// "| a | b |" without the outer bars; "\\|" is a bar in the text
private func tableCells(_ line: String) -> [String] {
    var cells: [String] = []
    var cell = ""
    var escaped = false
    for c in line {
        if c == "|", !escaped {
            cells.append(cell)
            cell = ""
        } else {
            if c == "|" { cell.removeLast() }       // the backslash
            cell.append(c)
        }
        escaped = c == "\\" && !escaped
    }
    cells.append(cell)
    if line.hasPrefix("|") { cells.removeFirst() }
    if cells.count > 1, cells[cells.count - 1].allSatisfy(\.isWhitespace) { cells.removeLast() }
    return cells.map { $0.trimmingCharacters(in: .whitespaces) }
}

/// the line under a table's header, "|:---|---:|"; nil for any other line
private func tableColumns(_ line: String) -> [ColumnSide]? {
    let trimmed = line.trimmingCharacters(in: .whitespaces)
    guard trimmed.contains("-"), trimmed.contains("|"), trimmed.allSatisfy({ "|:- \t".contains($0) }) else { return nil }
    var out: [ColumnSide] = []
    for cell in tableCells(trimmed) {
        let dashes = cell.drop { $0 == ":" }.prefix { $0 == "-" }
        guard !dashes.isEmpty, cell.count - dashes.count == (cell.hasPrefix(":") ? 1 : 0) + (cell.hasSuffix(":") ? 1 : 0) else { return nil }
        out.append(cell.hasSuffix(":") ? (cell.hasPrefix(":") ? .center : .end) : .start)
    }
    return out
}

private func heading(_ line: String) -> MarkdownBlock? {
    let marks = line.prefix { $0 == "#" }
    let rest = line[marks.endIndex...]
    guard (1...6).contains(marks.count), rest.first?.isWhitespace == true else { return nil }
    var title = rest.trimmingCharacters(in: .whitespaces)
    while title.hasSuffix("#") { title.removeLast() }
    return .heading(level: marks.count, text: title.trimmingCharacters(in: .whitespaces))
}

private func item(_ line: String) -> MarkdownBlock? {
    let space = line.prefix { $0.isWhitespace }
    let body = line[space.endIndex...]
    guard let first = body.first else { return nil }
    var marker = "\u{2022}"
    var after = body.index(after: body.startIndex)
    if first.isNumber {
        let digits = body.prefix { $0.isWholeNumber }
        guard (1...3).contains(digits.count), let end = body[digits.endIndex...].first, end == "." || end == ")" else { return nil }
        marker = digits + "."
        after = body.index(after: digits.endIndex)
    } else if first != "-" && first != "*" && first != "\u{2022}" && first != "+" {
        return nil
    }
    guard after < body.endIndex, body[after].isWhitespace else { return nil }
    return .item(marker: marker, text: String(body[after...].drop { $0.isWhitespace }), depth: space.count / 2)
}

/// A piece of a line with its style: **bold**, *italic* / _italic_ and `code`. Links are not made: a tap on an answer
/// never opens an address the model wrote.
public struct MarkdownSpan: Equatable, Sendable {
    public var text: String
    public var bold = false
    public var italic = false
    public var code = false

    public init(_ text: String, bold: Bool = false, italic: Bool = false, code: Bool = false) {
        (self.text, self.bold, self.italic, self.code) = (text, bold, italic, code)
    }
}

public func parseInline(_ text: String) -> [MarkdownSpan] {
    let s = Array(text)
    var out: [MarkdownSpan] = []
    var plain = ""
    func flush() {
        if !plain.isEmpty { out.append(MarkdownSpan(plain)) }
        plain = ""
    }
    func find(_ mark: [Character], from: Int) -> Int? {
        var j = from
        while j + mark.count <= s.count {
            if Array(s[j..<j + mark.count]) == mark { return j }
            j += 1
        }
        return nil
    }
    var i = 0
    while i < s.count {
        let c = s[i]
        if (c == "*" || c == "_"), i + 1 < s.count, s[i + 1] == c {
            if let end = find([c, c], from: i + 2), end > i + 2 {
                flush()
                out += parseInline(String(s[i + 2..<end])).map { var p = $0; p.bold = true; return p }
                i = end + 2
            } else {
                plain += String([c, c])
                i += 2
            }
        } else if c == "`", let end = find(["`"], from: i + 1), end > i + 1 {
            flush()
            out.append(MarkdownSpan(String(s[i + 1..<end]), code: true))
            i = end + 1
        } else if c == "*" || c == "_", i + 1 < s.count, !s[i + 1].isWhitespace,
                  i == 0 || !(s[i - 1].isLetter || s[i - 1].isNumber),
                  let end = find([c], from: i + 1), end > i + 1, !s[end - 1].isWhitespace {
            flush()
            out.append(MarkdownSpan(String(s[i + 1..<end]), italic: true))
            i = end + 1
        } else {
            plain.append(c)
            i += 1
        }
    }
    flush()
    return out
}
