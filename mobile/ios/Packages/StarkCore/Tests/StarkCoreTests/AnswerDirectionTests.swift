import Foundation
import Testing
@testable import StarkCore

/// The port of the desktop's answer-direction rule against the cases that rule gives
/// (frontend/tests/fixtures/answerDirection.json, made by frontend/tests/fixtures/answerDirectionCases.mjs and checked
/// there by answerDirection.test.mjs): every function, every text, in both contexts.
struct AnswerDirectionTests {
    struct Case: Decodable, Sendable {
        struct Words: Decodable, Sendable { let rtl: Int; let ltr: Int }
        struct Block: Decodable, Sendable { let dir: String; let inner: String }
        struct Pair<T: Decodable & Sendable>: Decodable, Sendable { let ltr: T; let rtl: T }
        let text: String
        let firstStrong: String
        let lastStrong: String
        let words: Words
        let decide: Pair<String>
        let block: Pair<Block>
        let ltrRuns: [[Run]]
        let latinRuns: [[Run]]
        let rtlRuns: [[Run]]
        let rtlFileRuns: [[Run]]
        let quoted: Pair<[[Run]]>
        let isolated: Pair<[[Run]]>
    }

    /// a number (a position) or a direction in a run [start, end, dir]
    enum Run: Decodable, Equatable, Sendable {
        case at(Int), dir(String)
        init(from decoder: Decoder) throws {
            let c = try decoder.singleValueContainer()
            if let n = try? c.decode(Int.self) { self = .at(n) } else { self = .dir(try c.decode(String.self)) }
        }
    }

    struct Answer: Decodable, Sendable { let id: String; let blocks: [String]; let ltr: String; let rtl: String }
    struct File: Decodable, Sendable { let texts: [Case]; let answers: [Answer] }

    static let file: File = {
        let url = URL(fileURLWithPath: #filePath)
        let root = (0..<7).reduce(url) { u, _ in u.deletingLastPathComponent() }
        let data = try! Data(contentsOf: root.appendingPathComponent("frontend/tests/fixtures/answerDirection.json"))
        return try! JSONDecoder().decode(File.self, from: data)
    }()

    private func name(_ d: TextDirection?) -> String { d?.rawValue ?? "" }
    private func runs(_ list: [DirectionRun]) -> [[Run]] {
        list.map { r in [.at(r.start), .at(r.end)] + (r.direction.map { [.dir($0.rawValue)] } ?? []) }
    }
    private func label(_ c: Case) -> Comment { Comment(rawValue: c.text.unicodeScalars.map { $0.isASCII ? String($0) : String(format: "\\u%04x", $0.value) }.joined()) }

    @Test func theSharedFileHasCases() {
        #expect(Self.file.texts.count >= 50 && Self.file.answers.count >= 9)
    }

    @Test(arguments: Self.file.texts.indices)
    func everyFunctionGivesWhatTheDesktopGives(index: Int) {
        let c = Self.file.texts[index], t = c.text, a = AnswerDirection.self
        #expect(name(a.firstStrong(t)) == c.firstStrong, label(c))
        #expect(name(a.lastStrong(t)) == c.lastStrong, label(c))
        let w = a.wordDirections(t)
        #expect(w.rtl == c.words.rtl && w.ltr == c.words.ltr, label(c))
        #expect(name(a.decide(t, prior: .ltr)) == c.decide.ltr, label(c))
        #expect(name(a.decide(t, prior: .rtl)) == c.decide.rtl, label(c))
        for (d, expected) in [(TextDirection.ltr, c.block.ltr), (.rtl, c.block.rtl)] {
            let b = a.block(t, answer: d)
            #expect(b.direction.rawValue == expected.dir && name(b.inner) == expected.inner, label(c))
        }
        #expect(runs(a.ltrRuns(t)) == c.ltrRuns, label(c))
        #expect(runs(a.latinRuns(t)) == c.latinRuns, label(c))
        #expect(runs(a.rtlRuns(t)) == c.rtlRuns, label(c))
        #expect(runs(a.rtlFileRuns(t)) == c.rtlFileRuns, label(c))
        #expect(runs(a.quotedRuns(t, block: .ltr)) == c.quoted.ltr, label(c))
        #expect(runs(a.quotedRuns(t, block: .rtl)) == c.quoted.rtl, label(c))
        #expect(runs(a.isolatedRuns(t, block: .ltr)) == c.isolated.ltr, label(c))
        #expect(runs(a.isolatedRuns(t, block: .rtl)) == c.isolated.rtl, label(c))
    }

    @Test(arguments: Self.file.answers.indices)
    func everyAnswerHasTheDesktopsMainDirection(index: Int) {
        let answer = Self.file.answers[index]
        #expect(AnswerDirection.answer(answer.blocks, ui: .ltr).rawValue == answer.ltr, Comment(rawValue: answer.id))
        #expect(AnswerDirection.answer(answer.blocks, ui: .rtl).rawValue == answer.rtl, Comment(rawValue: answer.id))
    }

    /// JavaScript's \w, \d and \b are ASCII: a Persian letter is no word character, a Persian digit no digit
    @Test func javaScriptPatternsKeepTheirMeaning() {
        #expect(JSRegex.icu(#"\w\d[\w.]"#) == "[A-Za-z0-9_][0-9][A-Za-z0-9_.]")
        #expect(JSRegex.icu(#"[\s([]a$"#) == #"[\s(\[]a\z"#)
        #expect(JSRegex(#"\bDec\b"#).test("\u{0645}Dec"))
        #expect(!JSRegex(#"^\d$"#).test("\u{06f5}"))
    }
}
