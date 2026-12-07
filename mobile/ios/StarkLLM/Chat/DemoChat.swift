#if DEBUG
import Foundation
import StarkCore

/// A PC that is not there: demo data for looking at the screens in the Simulator (`-StarkDemo YES`). Debug builds only,
/// and no connection is made.
struct DemoChatService: ChatService {
    static let pc = PairedPC(pcName: "Demo-PC", addresses: [], port: 1, fingerprint: "demo", deviceID: "demo")
    static var isOn: Bool { UserDefaults.standard.bool(forKey: "StarkDemo") }

    let answer = """
        ## Electricity
        The **additional payment** is 52.40 euros.

        - due on *15 December 2026*
        - new monthly amount: 81.00 euros

        > Please transfer the amount by 15 December.
        """
    private var full: String { UserDefaults.standard.bool(forKey: "StarkDemoTable") ? answer + table : answer }

    /// `-StarkDemoTable YES`: the answer ends with a table, one row in Persian (escaped: only the catalogs hold Arabic script)
    let table = """

        | Item | Amount | Due |
        |:-----|-------:|:---:|
        | Additional payment | 52.40 EUR | 15.12.2026 |
        | New monthly amount | 81.00 EUR | from January |
        | \u{067E}\u{0631}\u{062F}\u{0627}\u{062E}\u{062A} \u{0627}\u{0636}\u{0627}\u{0641}\u{0647} | 52.40 EUR | \u{0628}\u{0647} \u{0632}\u{0648}\u{062F}\u{06CC} |
        """

    /// `-StarkDemoMixed YES`: Persian names next to Latin ones (a sender, a workspace, a chat, a quotation), to look at
    /// the right-to-left layout. Escaped: only the catalogs hold Arabic script.
    static var mixed: Bool { UserDefaults.standard.bool(forKey: "StarkDemoMixed") }
    static let city = "\u{0634}\u{0647}\u{0631}\u{062F}\u{0627}\u{0631}\u{06CC} \u{062A}\u{0647}\u{0631}\u{0627}\u{0646}"
    static let letters = "\u{0646}\u{0627}\u{0645}\u{0647}\u{200C}\u{0647}\u{0627}"
    static let bill = "\u{0642}\u{0628}\u{0636} \u{0628}\u{0631}\u{0642} StarkLLM"
    static let quote = "\u{0638}\u{0631}\u{0641} \u{06F1}\u{06F4} \u{0631}\u{0648}\u{0632}"
    /// `-StarkDemoInput TEXT`: the question field starts with this text (the Simulator cannot type every script)
    static var input: String { isOn ? UserDefaults.standard.string(forKey: "StarkDemoInput") ?? "" : "" }
    private var question: String {
        Self.mixed ? "\u{0645}\u{0628}\u{0644}\u{063A} invoice.pdf \u{0686}\u{0642}\u{062F}\u{0631} \u{0627}\u{0633}\u{062A}\u{061F}"
            : "How much do I have to pay, and by when?"
    }
    private var title: String { Self.mixed ? Self.bill : "Electricity bill" }

    func hello() async throws -> Hello { Hello(pcName: "Demo-PC", version: "2.7.0", signedIn: true, level: level, via: "home") }
    func workspaces() async throws -> [Workspace] { [Workspace(id: 1, name: Self.mixed ? Self.letters : "Letters"), Workspace(id: 2, name: "Books")] }
    func models() async throws -> [String] { ["llama3.2:3b", "qwen3:8b"] }
    func chats(workspaceID: Int) async throws -> [ChatSummary] {
        workspaceID == 1 ? [ChatSummary(id: 42, title: title, createdAt: "2026-11-29")] : []
    }
    func session(chatID: Int) async throws -> ChatSession {
        // `-StarkDemoWriting YES`: the answer is still being written
        if UserDefaults.standard.bool(forKey: "StarkDemoWriting") {
            return ChatSession(chatID: 42, title: title, messages: [
                SessionMessage(role: "user", content: question),
                SessionMessage(role: "assistant", content: String(answer.prefix(60)), status: "generating"),
            ], generating: true, answerStatus: "generating")
        }
        return ChatSession(chatID: 42, title: title, messages: [
            SessionMessage(role: "user", content: question),
            SessionMessage(role: "assistant", content: full, sources: AnswerSources(
                documents: ["electricity.pdf (Page 2 (OCR))", "contract.pdf"],
                unverifiedQuotes: ["within 14 days"] + (Self.mixed ? [Self.quote] : []))),
        ])
    }
    /// `-StarkDemoLevel manage`
    private var level: String { UserDefaults.standard.string(forKey: "StarkDemoLevel") ?? "work" }

    func home() async throws -> Home {
        try JSONDecoder().decode(Home.self, from: Data(#"""
        {"today":"2026-11-30","recent":[
        {"id":1,"filename":"reminder.pdf","sender":"Global Debt Recovery Services","letter_kind":"reminder","asked_amount":"148.90 GBP","suspicious":true},
        {"id":2,"filename":"eaux.png","sender":"\#(Self.mixed ? Self.city : "Eaux de Paris")","letter_kind":"invoice","letter_amount":"63,40 EUR","ai_note":true},
        {"id":3,"filename":"rent.pdf","sender":"Housing Association","letter_kind":"rent_increase","letter_amount":"812,40 EUR"}]}
        """#.utf8))
    }
    func inboxCount() async throws -> Int { 3 }
    func pcStatus() async throws -> PCStatus {
        // `-StarkDemoPCOffline YES`: the privacy switch on the PC is not on "Connected"
        if UserDefaults.standard.bool(forKey: "StarkDemoPCOffline") { throw APIError(.pcOffline) }
        let now = Date().timeIntervalSince1970 * 1000
        return try JSONDecoder().decode(PCStatus.self, from: Data(#"""
        {"version":"2.7.0","level":"\#(level)","backup":{"enabled":true,"lastSuccess":\#(now - 7_200_000),"nextDue":\#(now + 79_200_000)},"protection":{"enabled":true}}
        """#.utf8))
    }
    func engineStatus() async throws -> EngineStatus {
        try JSONDecoder().decode(EngineStatus.self, from: Data(#"{"text_model":{"name":"qwen3:8b","status":"online"}}"#.utf8))
    }
    func action(_ name: String) async throws -> Bool {
        try await Task.sleep(for: .seconds(1))
        return true
    }
    func deadlines() async throws -> Deadlines {
        try JSONDecoder().decode(Deadlines.self, from: Data(#"""
        {"today":"2026-11-30","deadlines":[
        {"key":"a","date":"2026-11-20","state":"overdue","days":-10,"sender":"\#(Self.mixed ? Self.city : "City of Aachen")","amount":"35,00 EUR","text":"Please pay by 20 November.","filename":"fine.pdf"},
        {"key":"b","date":"2026-11-30","state":"today","days":0,"title":"Contract","text":"The contract ends today."},
        {"key":"c","date":"2026-12-03","state":"soon","days":3,"sender":"Tax office","text":"Send the form.","filename":"tax.pdf"},
        {"key":"d","date":"2026-12-15","state":"upcoming","days":15,"sender":"Stadtwerke Aachen GmbH","amount":"52,40 EUR","text":"The additional payment is due.","filename":"electricity.pdf"},
        {"key":"e","date":"2026-11-01","state":"overdue","days":-29,"sender":"Library","text":"Return the book.","done":true}]}
        """#.utf8))
    }
    func upload(workspaceID: Int, file: URL, fileName: String, mimeType: String,
                onProgress: @escaping @Sendable (Double) -> Void) async throws -> UploadResult {
        for n in 1...20 {
            try await Task.sleep(for: .milliseconds(400))
            onProgress(Double(n) / 20)
        }
        return UploadResult(id: 7, status: "extracting")
    }
    func documentStatus(workspaceID: Int, documentID: Int) async throws -> UploadResult { UploadResult(id: 7, status: "indexed") }
    func transcribe(audio: Data, fileName: String, mimeType: String, uiLanguage: String?) async throws -> Transcription {
        try await Task.sleep(for: .seconds(2))
        // unsure of the language: the line "Written down as English." with "Change to German" shows in the demo
        return Transcription(text: "Which deadlines are coming up?", language: "en", uncertain: true, alternatives: ["de"], id: "demo")
    }
    func transcribeAgain(id: String, language: String) async throws -> Transcription {
        try await Task.sleep(for: .seconds(1))
        return Transcription(text: "Welche Fristen stehen an?", language: language, id: id)
    }
    func dictationDone(id: String, kept: Bool) async throws {}
    func setDeadlineDone(key: String, done: Bool) async throws {}
    func stopAnswer(chatID: Int) async throws {}
    func deleteChat(chatID: Int) async throws {}
    func ask(_ request: ChatRequest, onChat: @Sendable (Int) -> Void, onText: @Sendable (String) -> Void) async throws -> Int {
        try await Task.sleep(for: .seconds(2))
        // `-StarkDemoOffline YES`: the PC cannot be reached
        if UserDefaults.standard.bool(forKey: "StarkDemoOffline") { throw APIError(.unreachable) }
        onChat(42)
        for n in stride(from: 0, through: full.count, by: 8) {
            onText(String(full.prefix(n)))
            try await Task.sleep(for: .milliseconds(80))
        }
        onText(full)
        return 42
    }
}
#endif
