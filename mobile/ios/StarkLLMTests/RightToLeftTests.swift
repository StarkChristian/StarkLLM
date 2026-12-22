import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Names, file names and amounts from the PC are isolated in the app's lines, so a right-to-left line keeps them whole
/// ("63,40 EUR", not "EUR 63,40"; "letter.pdf", with its dot where it belongs)
@MainActor
struct RightToLeftTests {
    @Test func aTextPutIntoASentenceIsIsolated() {
        #expect(L.format("attach_hint", "Letters").contains("\u{2068}Letters\u{2069}"))
        #expect(L.format("queue_full_ios", 3) == String(format: String(localized: "queue_full_ios"), locale: .current, 3), "numbers stay as they are")
    }

    @Test func theSourceLineIsolatesTheFileName() {
        let line = AnswerView.readable("electricity.pdf (Page 2 (OCR))")
        #expect(line.contains("\u{2068}electricity.pdf\u{2069} · "))
        #expect(AnswerView.readable("contract.pdf") == "contract.pdf")
    }

    @Test func theModelLineIsolatesTheModelName() throws {
        let engine = try JSONDecoder().decode(EngineStatus.self, from: Data(#"{"text_model":{"name":"qwen3:8b","status":"online"}}"#.utf8))
        #expect(ThisPCView.model(engine, loading: false).contains("\u{2068}qwen3:8b\u{2069} · "))
    }
}
