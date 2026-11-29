import Foundation

/// One block of an answer: the model writes Markdown (the PC's chat shows it formatted too). Android: `MarkdownParse.kt`.
public enum MarkdownBlock: Equatable, Sendable {
    case heading(level: Int, text: String)
    case paragraph(String)
    case item(marker: String, text: String, depth: Int)
    case code(String)
    case quote(String)
    case rule
}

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
        } else if line.wholeMatch(of: #/\s*([-*_])(\s*\1){2,}\s*/#) != nil {
            flush()
            out.append(.rule)
        } else if let m = line.wholeMatch(of: #/(\#{1,6})\s+(.*)/#) {
            flush()
            var title = m.2.trimmingCharacters(in: .whitespaces)
            while title.hasSuffix("#") { title.removeLast() }
            out.append(.heading(level: m.1.count, text: title.trimmingCharacters(in: .whitespaces)))
        } else if let m = line.wholeMatch(of: #/(\s*)[-*•+]\s+(.*)/#) {
            flush()
            out.append(.item(marker: "•", text: String(m.2), depth: m.1.count / 2))
        } else if let m = line.wholeMatch(of: #/(\s*)(\d{1,3})[.)]\s+(.*)/#) {
            flush()
            out.append(.item(marker: "\(m.2).", text: String(m.3), depth: m.1.count / 2))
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
