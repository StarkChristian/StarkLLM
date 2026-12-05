import Foundation

// The direction of an answer with mixed right-to-left and left-to-right text: the desktop's rule
// (frontend/src/utils/answerBidi.js and the parts of frontend/src/utils/bidi.js it uses), ported line by line so both
// apps lay out the same answer the same way (docs/ios-answer-direction.md).
//
// Per block, not per answer: the answer has one main direction (answerDirection), every paragraph, heading, list item,
// table cell and quote its own (blockDirection); inside a block the runs of the other direction are isolated
// (isolatedRuns): Latin terms with digits or signs ("Windows 11", "16 GB", "C++") in right-to-left text, Arabic and
// Persian words in left-to-right text, a quotation in the other direction as a whole.
//
// Positions are UTF-16 offsets, as in JavaScript: the tests check this port against the cases the desktop rule gives
// (frontend/tests/fixtures/answerDirection.json). The regular expressions are written as in the JavaScript file and
// translated for ICU by `JSRegex` (\w, \d and \b are ASCII in JavaScript, Unicode in ICU). A change of the desktop
// rule makes the shared cases change and these tests fail until the port follows.

public enum TextDirection: String, Sendable, Equatable {
    case ltr, rtl
    public var other: TextDirection { self == .rtl ? .ltr : .rtl }
}

/// A piece of a text to isolate: UTF-16 offsets, and the direction it reads in
public struct DirectionRun: Equatable, Sendable {
    public let start: Int
    public let end: Int
    public let direction: TextDirection?

    public init(_ start: Int, _ end: Int, _ direction: TextDirection? = nil) {
        self.start = start
        self.end = end
        self.direction = direction
    }
}

/// A block's direction; `inner` is set when the block keeps the answer's side but holds only one or two words of the
/// other direction: they are then isolated as a whole ("Thank you!" in a Persian answer keeps its "!" at its end).
public struct BlockDirection: Equatable, Sendable {
    public let direction: TextDirection
    public let inner: TextDirection?
}

/// Words by the direction of their first letter
public struct WordCount: Equatable, Sendable {
    public var rtl = 0
    public var ltr = 0
    public subscript(_ d: TextDirection) -> Int { d == .rtl ? rtl : ltr }
}

public enum AnswerDirection {
    // ── letters and words (bidi.js) ───────────────────────────────────────────────────────────────────────────────

    /// Hebrew, Arabic, Syriac, Thaana, NKo, Samaritan, Mandaic and their presentation forms
    static func isRightToLeft(_ v: UInt32) -> Bool {
        (0x0590...0x08FF).contains(v) || (0xFB1D...0xFDFF).contains(v) || (0xFE70...0xFEFC).contains(v)
    }

    static func isLetter(_ s: Unicode.Scalar) -> Bool {
        switch s.properties.generalCategory {
        case .uppercaseLetter, .lowercaseLetter, .titlecaseLetter, .modifierLetter, .otherLetter: true
        default: false
        }
    }

    static func letterDirection(_ s: Unicode.Scalar) -> TextDirection? {
        guard isLetter(s) else { return nil }
        return isRightToLeft(s.value) ? .rtl : .ltr
    }

    /// The direction of the first letter; nil when the text has no letter
    public static func firstStrong(_ text: String) -> TextDirection? {
        for s in text.unicodeScalars { if let d = letterDirection(s) { return d } }
        return nil
    }

    /// The direction of the last letter; nil when the text has no letter
    public static func lastStrong(_ text: String) -> TextDirection? {
        for s in text.unicodeScalars.reversed() { if let d = letterDirection(s) { return d } }
        return nil
    }

    /// Words (separated by spaces) by the direction of their first letter
    public static func wordDirections(_ text: String) -> WordCount {
        var count = WordCount()
        for word in JSRegex.space.split(text) {
            switch firstStrong(word) {
            case .rtl?: count.rtl += 1
            case .ltr?: count.ltr += 1
            case nil: break
            }
        }
        return count
    }

    // ── left-to-right runs in any text (bidi.js ltrRuns) ──────────────────────────────────────────────────────────

    static let months = "January|February|March|April|May|June|July|August|September|October|November|December"
        + "|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec"
    static let extensions = "pdf|docx?|xlsx?|pptx?|od[tsp]|rtf|txt|md|csv|tsv|json|xml|ya?ml|html?|epub|eml|msg|png|jpe?g|gif"
        + "|webp|bmp|tiff?|heic|svg|mp3|mp4|m4a|wav|ogg|webm|mov|zip|7z|rar|tar|gz|exe|msi|ps1|bat|cmd|sh|py|m?js|jsx|tsx?"
        + "|css|log|ini|cfg|conf|toml|sql|db|ics|vcf"
    static let currencies = "EUR|USD|GBP|CHF|TRY|JPY|CNY|CAD|AUD|NZD|SEK|NOK|DKK|PLN|CZK|HUF|INR|BRL|MXN|IRR|IRT|AED|SAR|EGP|QAR|KWD"
    static let amount = #"\d+(?:[.,]\d+)*"#
    static let openEnd = #"[^\s<>"'\u00ab\u00bb\u060c\u061b\u061f]"#

    static let ltrRun = JSRegex([
        #"(?:https?|ftp|file):\/\/"# + openEnd + "+",
        #"(?<![\w.-])www\."# + openEnd + "+",
        #"(?<![\w.%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"#,
        #"(?<![\w])[A-Za-z]:\\"# + openEnd + "*",
        #"(?<![\w.\/-])(?:~|\.\.?)\/[\w.\/-]+|(?<![\w.\/-])\/[\w.-]+(?:\/[\w.-]+)+\/?"#,
        #"(?<![\w.+-])[A-Za-z0-9][\w.+-]*\.(?:"# + extensions + #")(?![\w])"#,
        #"(?<![\w.-])\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?)?(?![\w])"#,
        #"(?<![\w.])\d{1,2}\.?\s+(?:"# + months + #")\b\.?(?:,?\s+\d{4}\b)?"#,
        #"\b(?:"# + months + #")\.?\s+\d{1,2}(?:st|nd|rd|th)?\b(?:,?\s+\d{4}\b)?"#,
        #"\b(?:"# + months + #")\.?\s+\d{4}\b"#,
        #"(?<![\w.])v\d+(?:\.\d+)+(?:[-+][\w.]*\w)?(?![\w])|(?<![\w.])\d+\.\d+\.\d+(?:[-+][\w.]*\w)?(?![\w.])"#,
        #"\b(?:"# + currencies + #")\s?"# + amount + #"|(?<![\w.,])"# + amount + #"\s?(?:"# + currencies + #")\b"#,
    ].joined(separator: "|"), caseInsensitive: true)

    /// a run stops at the sentence's punctuation; a closing bracket stays only when the run opened it
    static func trimRun(_ run: [UInt16]) -> [UInt16] {
        var s = run
        func count(_ c: Character) -> Int { s.filter { $0 == c.utf16.first! }.count }
        while let last = s.last {
            if ".,;:!?".utf16.contains(last) { s.removeLast(); continue }
            if last == 0x29, count("(") < count(")") { s.removeLast(); continue }
            if last == 0x5D, count("[") < count("]") { s.removeLast(); continue }
            break
        }
        return s
    }

    /// The left-to-right runs of a text: file names, web and e-mail addresses, paths, Latin and ISO dates, versions,
    /// amounts with a currency code
    public static func ltrRuns(_ text: String) -> [DirectionRun] {
        let u = Array(text.utf16)
        return ltrRun.matches(text).compactMap { m in
            let run = trimRun(Array(u[m.range.location..<m.range.location + m.range.length]))
            return run.isEmpty ? nil : DirectionRun(m.range.location, m.range.location + run.count)
        }
    }

    // ── measuring a text (answerBidi.js) ──────────────────────────────────────────────────────────────────────────

    static let rtl = #"\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc"#

    /// the text with the runs replaced by a space (runs in order; one inside the one before is skipped)
    static func without(_ text: [UInt16], _ runs: [DirectionRun]) -> [UInt16] {
        var out: [UInt16] = []
        var at = 0
        for r in runs {
            if r.start < at { continue }
            out += text[at..<r.start]
            out.append(0x20)
            at = r.end
        }
        return out + text[min(at, text.count)...]
    }

    static func string(_ u: [UInt16]) -> String { String(decoding: u, as: UTF16.self) }
    static func string(_ u: ArraySlice<UInt16>) -> String { String(decoding: u, as: UTF16.self) }

    static func withoutTechnicalRuns(_ text: String) -> String {
        string(without(Array(text.utf16), ltrRuns(text)))
    }

    static let quoted = JSRegex(#"(["\u201c\u201e\u00ab])([^"\u201c\u201d\u201e\u00ab\u00bb\n]{1,400})(["\u201d\u201c\u00bb])"#)
    static let closes: [String: String] = ["\"": "\"", "\u{201c}": "\u{201d}", "\u{201e}": "\u{201c}\u{201d}", "\u{ab}": "\u{bb}"]
    static let quoteOpen = JSRegex(#"["\u201c\u201e\u00ab]"#)

    static func quotations(_ text: String) -> [DirectionRun] {
        quoted.matches(text).compactMap { m in
            let open = m.group(1, in: text), body = m.group(2, in: text), close = m.group(3, in: text)
            guard closes[open]?.contains(close) == true else { return nil }
            let start = m.range.location + open.utf16.count
            return DirectionRun(start, start + body.utf16.count)
        }
    }

    /// a quotation still open at the end of the text: an answer that is being written
    static func openQuotation(_ text: String, _ closed: [DirectionRun]) -> [DirectionRun] {
        let u = Array(text.utf16)
        let from = closed.last.map { $0.end + 1 } ?? 0
        guard from <= u.count, let m = quoteOpen.matches(string(u[from...])).first else { return [] }
        return [DirectionRun(from + m.range.location + 1, u.count)]
    }

    /// a Latin word as a sentence has it ("the", "opens"), not a name ("Docker") or a term ("qwen3")
    static let sentenceWord = JSRegex(#"^[^A-Za-z\u00c0-\u024f\d]*[a-z\u00df-\u00ff][A-Za-z\u00c0-\u024f'\u2019-]*[^A-Za-z\u00c0-\u024f\d]*$"#)
    static let spaces = JSRegex(#"[ \u00a0]+"#)

    struct Measure {
        let first: TextDirection?
        let last: TextDirection?
        let words: WordCount
        let sentence: Int
    }

    static func measure(_ text: String) -> Measure {
        var own = withoutTechnicalRuns(text)
        let closed = quotations(own)
        let unquoted = string(without(Array(own.utf16), closed + openQuotation(own, closed)))
        if firstStrong(unquoted) != nil { own = unquoted }
        let ownU = Array(own.utf16)
        let short = latinRuns(own).filter { r in spaces.splitCount(string(ownU[r.start..<r.end])) <= 3 }
        let s = string(without(ownU, short))
        return Measure(first: firstStrong(s), last: lastStrong(own), words: wordDirections(s),
                       sentence: JSRegex.space.split(s).filter { sentenceWord.test($0) }.count)
    }

    // ── the directions ────────────────────────────────────────────────────────────────────────────────────────────

    /// The direction of a text read in a context of the direction `prior` (the page for an answer, the answer for a
    /// block); nil when the text has no letter. The context is only left on clear evidence (see answerBidi.js).
    public static func decide(_ text: String, prior: TextDirection = .ltr) -> TextDirection? {
        let m = measure(text)
        guard let first = m.first else { return nil }
        let other = prior.other, words = m.words
        if words[prior] == 0 { return words[other] >= 3 && (other == .rtl || m.sentence >= 1) ? other : prior }
        if prior == .rtl {
            return m.sentence >= 2 && words.ltr > words.rtl && (first == .ltr || words.ltr >= 3 * words.rtl) ? .ltr : .rtl
        }
        if first == .rtl { return m.sentence >= 1 && words.ltr >= words.rtl && m.last == .ltr ? .ltr : .rtl }
        return words.rtl > words.ltr || (words.rtl >= 2 && words.rtl > m.sentence) ? .rtl : .ltr
    }

    /// The main direction of an answer in an app of the direction `ui`: every block of at least three words votes
    /// with its words (at most 20); a tie or no vote: the app's
    public static func answer(_ blocks: [String], ui: TextDirection = .ltr) -> TextDirection {
        var votes = WordCount()
        for block in blocks {
            let total = measure(block).words.rtl + measure(block).words.ltr
            if total < 3 { continue }
            switch decide(block, prior: ui) {
            case .rtl?: votes.rtl += min(total, 20)
            case .ltr?: votes.ltr += min(total, 20)
            case nil: break
            }
        }
        if votes.rtl > votes.ltr { return .rtl }
        if votes.ltr > votes.rtl { return .ltr }
        return ui
    }

    /// A block of an answer of the direction `answer`
    public static func block(_ text: String, answer: TextDirection = .ltr) -> BlockDirection {
        let dir = decide(text, prior: answer) ?? answer
        let words = wordDirections(withoutTechnicalRuns(text)) // here a term counts: "9.3 GB" alone in a table cell
        if dir == answer, words[answer] == 0, words[answer.other] > 0 { return BlockDirection(direction: dir, inner: answer.other) }
        return BlockDirection(direction: dir, inner: nil)
    }

    // ── Latin terms in a right-to-left block ──────────────────────────────────────────────────────────────────────

    static let l = #"A-Za-z\u00c0-\u024f"#
    static let word = #"\d*["# + l + "][" + l + "0-9]*"
    static let num = #"\d+(?:[.,:]\d+)*"#
    static let atom = #"(?:[.#@$\u20ac\u00a3~]?"# + word + #"(?:\+\+|[+#])?(?!["# + l + #"0-9])|[-\u2212+]?[$\u20ac\u00a3]?"#
        + num + #"(?:[ \u00a0]?(?:[%\u2030$\u20ac\u00a3]|\u00b0[CF]?))?)"#
    static let join = #"(?: [-\u2013&+\u00d7=/*] |, |[ \u00a0]|[-_./:+&'\u2019\u00d7=*@\\])"#
    static let chain = atom + "(?:" + join + atom + ")*"
    static let latinRun = JSRegex([
        #"(?<![\w+])\+\d[\d ()/-]{5,}\d"#, // a telephone number: +49 30 1234567
        #"(?<!["# + l + #"0-9.,:])"# + atom + "(?:" + join + "(?:" + atom + #"|\("# + chain + #"\)))*"#,
    ].joined(separator: "|"))

    /// a number in front of a Latin word belongs to it only when the word is a unit
    static let units = Set(("GB MB KB TB PB GiB MiB KiB kB Gb Mb kb bit bits byte bytes kg g mg km m cm mm nm mi ft ms s "
        + "sec min h hr Hz kHz MHz GHz W kW MW GW Wh kWh MWh V mV kV A mA mAh Ah K px pt em rem dpi ppi fps rpm bps kbps Mbps "
        + "Gbps l L ml mL x AM PM am pm token tokens tok core cores thread threads GPU CPU RAM VRAM EUR USD GBP CHF").split(separator: " ").map(String.init))
    static let leadingNumbers = JSRegex(#"^((?:[-\u2212+]?"# + num + #"(?:[ \u00a0]?(?:%|\u00b0))?(?:, |[ \u00a0]))+)([.#@$\u20ac\u00a3~]?\d*["# + l + "][" + l + "0-9]*)")
    static let lastNumber = JSRegex(#"[-\u2212+]?"# + num + #"[ \u00a0]$"#)
    static let latinLetter = JSRegex("[" + l + "]")
    static let leadingSign = JSRegex(#"^[.#@$\u20ac\u00a3~]"#)
    static let beforeSign = JSRegex(#"[\s([]"#)
    static let numberSign = JSRegex(#"[=+\u00d7*%\u2030\u00b0$\u20ac\u00a3]"#)
    static let negative = JSRegex(#"^[-\u2212]\d"#)
    static let notPlainWords = JSRegex(#"[^A-Za-z\u00c0-\u024f \u00a0]"#)

    /// The Latin terms of a text that need isolation in right-to-left text
    public static func latinRuns(_ text: String) -> [DirectionRun] {
        let u = Array(text.utf16)
        var out: [DirectionRun] = []
        for m in latinRun.matches(text) {
            var start = m.range.location
            var run = Array(u[start..<start + m.range.length])
            // ".docx" after an Arabic file name, "#" or "@" inside a word: the sign belongs to what stands before it
            if leadingSign.test(string(run)), start > 0, !beforeSign.test(string(u[(start - 1)..<start])) {
                start += 1
                run.removeFirst()
            }
            if let head = leadingNumbers.matches(string(run)).first {
                let numbers = head.group(1, in: string(run)), name = head.group(2, in: string(run))
                let unit = lastNumber.matches(numbers).first
                let cut = unit != nil && units.contains(name) ? unit!.range.location : numbers.utf16.count
                start += cut
                run.removeFirst(cut)
            }
            let r = string(run)
            if !latinLetter.test(r) {
                // numbers only: a sum, a signed number and a telephone number keep their order; a number with its
                // percent, degree or currency sign does not
                if !numberSign.test(r), !negative.test(r) { continue }
            } else if !notPlainWords.test(r) {
                continue // plain words
            }
            out.append(DirectionRun(start, start + run.count))
        }
        return out
    }

    // ── right-to-left words in a left-to-right block ──────────────────────────────────────────────────────────────

    static let rw = "[" + rtl + "][" + rtl + #"\u200c\u200d]*"#
    static let rtlRun = JSRegex(rw + #"(?:(?:[ \u00a0]|[ \u00a0]?[-\u2013/:,][ \u00a0]?)(?:\d+(?:[.,:/]\d+)*%?[ \u00a0])?"# + rw + #")*[!?]*"#)
    static let rtlFile = JSRegex(rw + #"(?:[ \u00a0_-]"# + rw + #"|[ \u00a0_-]?\d+)*\.(?:"# + extensions + #")(?![\w])"#, caseInsensitive: true)

    /// The file names in Arabic script of a text
    public static func rtlFileRuns(_ text: String) -> [DirectionRun] {
        rtlFile.matches(text).map { DirectionRun($0.range.location, $0.range.location + $0.range.length) }
    }

    /// The right-to-left runs of a text
    public static func rtlRuns(_ text: String) -> [DirectionRun] {
        rtlRun.matches(text).map { DirectionRun($0.range.location, $0.range.location + $0.range.length) }
    }

    // ── quotations, and all runs ──────────────────────────────────────────────────────────────────────────────────

    /// The quotations of a text that read the other way than `block` (without the marks)
    public static func quotedRuns(_ text: String, block: TextDirection = .ltr) -> [DirectionRun] {
        let u = Array(text.utf16)
        return quotations(text).compactMap { q in
            let m = measure(string(u[q.start..<q.end]))
            return m.first == block.other && m.words[block.other] > m.words[block] ? DirectionRun(q.start, q.end, block.other) : nil
        }
    }

    /// All runs of a text to isolate in a block of the direction `block`, in order, not overlapping
    public static func isolatedRuns(_ text: String, block: TextDirection = .ltr) -> [DirectionRun] {
        let quotes = quotedRuns(text, block: block)
        let plain = block == .rtl
            ? (ltrRuns(text) + latinRuns(text)).map { DirectionRun($0.start, $0.end, .ltr) }
            : rtlRuns(text).map { DirectionRun($0.start, $0.end, .rtl) }
        let files = rtlFileRuns(text).map { DirectionRun($0.start, $0.end, .rtl) }
        func overlaps(_ r: DirectionRun, _ list: [DirectionRun]) -> Bool { list.contains { r.start < $0.end && r.end > $0.start } }
        let all = quotes + files.filter { !overlaps($0, quotes) } + plain.filter { !overlaps($0, quotes) && !overlaps($0, files) }
        // stable, as JavaScript's sort: by start, the longer first
        let runs = all.enumerated().sorted { a, b in
            a.element.start != b.element.start ? a.element.start < b.element.start
                : a.element.end != b.element.end ? a.element.end > b.element.end : a.offset < b.offset
        }.map(\.element)
        var out: [DirectionRun] = []
        for run in runs {
            if let last = out.last, run.start < last.end {
                // two rules found parts of one run
                if run.end > last.end, run.direction == last.direction { out[out.count - 1] = DirectionRun(last.start, run.end, last.direction) }
                continue
            }
            out.append(run)
        }
        return out
    }
}

/// A regular expression written as in JavaScript (no `u` flag), run by ICU with JavaScript's meaning: \w, \d and \b
/// are ASCII, $ is the end of the text, and "[" inside a class is a plain character.
struct JSRegex: @unchecked Sendable {
    let regex: NSRegularExpression

    init(_ js: String, caseInsensitive: Bool = false) {
        // swiftlint:disable:next force_try
        regex = try! NSRegularExpression(pattern: Self.icu(js), options: caseInsensitive ? [.caseInsensitive] : [])
    }

    static let space = JSRegex(#"\s+"#)

    static let wordChar = "A-Za-z0-9_"
    static let boundary = "(?:(?<=[\(wordChar)])(?![\(wordChar)])|(?<![\(wordChar)])(?=[\(wordChar)]))"

    static func icu(_ js: String) -> String {
        var out = ""
        var inClass = false
        var classStart = false
        var chars = Array(js)[...]
        while let c = chars.popFirst() {
            let first = classStart
            classStart = false
            if c == "\\", let n = chars.popFirst() {
                switch (n, inClass) {
                case ("w", true): out += wordChar
                case ("w", false): out += "[\(wordChar)]"
                case ("d", true): out += "0-9"
                case ("d", false): out += "[0-9]"
                case ("b", false): out += boundary
                default: out += "\\\(n)"
                }
                continue
            }
            switch c {
            case "[" where inClass: out += "\\["
            case "[":
                inClass = true
                classStart = true
                out += "["
            case "^" where first:
                classStart = true
                out += "^"
            case "]" where inClass && !first:
                inClass = false
                out += "]"
            case "&" where inClass: out += "\\&"
            case "$" where !inClass: out += "\\z"
            default: out.append(c)
            }
        }
        return out
    }

    func matches(_ text: String) -> [NSTextCheckingResult] {
        regex.matches(in: text, range: NSRange(location: 0, length: (text as NSString).length))
    }

    func test(_ text: String) -> Bool {
        regex.firstMatch(in: text, range: NSRange(location: 0, length: (text as NSString).length)) != nil
    }

    /// JavaScript's text.split(regex)
    func split(_ text: String) -> [String] {
        let ns = text as NSString
        var out: [String] = []
        var at = 0
        for m in matches(text) where m.range.length > 0 {
            out.append(ns.substring(with: NSRange(location: at, length: m.range.location - at)))
            at = m.range.location + m.range.length
        }
        out.append(ns.substring(from: at))
        return out
    }

    func splitCount(_ text: String) -> Int { split(text).count }
}

extension NSTextCheckingResult {
    func group(_ n: Int, in text: String) -> String {
        let r = range(at: n)
        return r.location == NSNotFound ? "" : (text as NSString).substring(with: r)
    }
}
