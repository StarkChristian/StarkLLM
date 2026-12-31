import Foundation
import StarkCore
import StarkLink

/// A PC that is not there: sample letters, chats and deadlines in the app's language, for trying the app without a PC
/// ("Try the demo" on the pairing screen; App Review) and for the screenshots (`-StarkDemo YES`). No connection is made
/// and nothing leaves the phone; a bar on every screen says that it is a demo and ends it.
struct DemoChatService: ChatService {
    static var pc: PairedPC {
        PairedPC(pcName: String(localized: "demo_pc"), addresses: [], port: 1, fingerprint: "demo", deviceID: "demo")
    }
    static var isOn: Bool { UserDefaults.standard.bool(forKey: key) }
    static let key = "StarkDemo"

    /// The PCs that the menu and "This computer" list. The demo lists only its own PC: no name or address of a PC that this
    /// device is paired with stands among sample data (screenshots, showing the app to somebody).
    static func listed(_ shown: PairedPC, stored: [PairedPC], demo: Bool) -> [PairedPC] {
        demo || stored.isEmpty ? [shown] : stored
    }

    /// the demo starts (the pairing screen's button); the share extension shows it too
    static func start() {
        UserDefaults.standard.set(true, forKey: key)
        AppGroup.defaults?.set(true, forKey: key)
    }

    /// the demo ends: back to the pairing screen, or to the PC paired meanwhile
    static func end() {
        memory.forget()
        UserDefaults.standard.set(false, forKey: key)
        AppGroup.defaults?.set(false, forKey: key)
    }

    /// `-StarkDemoLatin YES`: an English chat in any app language (an answer with a list, a source named like
    /// 07_rechnung_de.txt, a title ending in "?"), to look at Latin text in a right-to-left app (#652)
    static var latin: Bool { UserDefaults.standard.bool(forKey: "StarkDemoLatin") }
    static let latinAnswer = """
        The additional payment is **52.40 EUR**.

        - due on 15 December
        - new monthly amount: 81.00 EUR
        - contract number 4711-B (see 07_rechnung_de.txt)

        Please transfer the amount within 14 days.
        """
    /// the sample answer about the electricity bill, with the due date of its deadline (`billDays`) written as the
    /// deadlines page writes it
    let answer = latin ? latinAnswer : L.format("demo_answer", Dates.deadline(day(billDays)))
    /// the 52.40 of the electricity bill are due in this many days, the 14 days that its letter gives
    static let billDays = 14
    /// the version the demo's PC shows
    static let pcVersion = "2.9.0"
    /// an amount in euros as the app's language writes it ("52,40 \u{20AC}")
    static func euros(_ amount: Decimal, locale: Locale = .current) -> String {
        amount.formatted(.currency(code: "EUR").locale(locale))
    }
    /// `-StarkDemoHour 9`: the greeting of this hour, whatever the clock says (the store pictures' status bar shows 9:41)
    static var hour: Int? { isOn ? UserDefaults.standard.string(forKey: "StarkDemoHour").flatMap(Int.init) : nil }
    private var full: String { UserDefaults.standard.bool(forKey: "StarkDemoTable") ? answer + table : answer }

    /// `-StarkDemoTable YES`: the answer ends with a table, one row in Persian (escaped: only the catalogs hold Arabic script)
    let table = """

        | Item | Amount | Due |
        |:-----|-------:|:---:|
        | Additional payment | 52.40 EUR | \(Dates.show(day(billDays))) |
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
        Self.latin ? "Which deadlines are coming up?" : Self.mixed ? "\u{0645}\u{0628}\u{0644}\u{063A} invoice.pdf \u{0686}\u{0642}\u{062F}\u{0631} \u{0627}\u{0633}\u{062A}\u{061F}"
            : String(localized: "demo_question")
    }
    private var title: String {
        Self.latin ? "Which deadlines are coming up?" : Self.mixed ? Self.bill : String(localized: "demo_chat_title")
    }

    /// `-StarkDemoColdStart YES`: the app starts while the PC cannot be reached, with what was kept from before (#668)
    static var coldStart: Bool { UserDefaults.standard.bool(forKey: "StarkDemoColdStart") }

    func hello() async throws -> Hello {
        if Self.coldStart {
            try await Task.sleep(for: .seconds(2))
            throw APIError(.unreachable)
        }
        return answered
    }
    private var answered: Hello { Hello(pcName: Self.pc.pcName, version: Self.pcVersion, signedIn: true, level: level, via: "home",
                                          features: ["answer_reports"] + (UserDefaults.standard.bool(forKey: "StarkDemoWebSearch") ? ["web_search"] : [])) }
    func workspaces() async throws -> [Workspace] { sampleWorkspaces }
    var sampleWorkspaces: [Workspace] {
        [Workspace(id: 1, name: Self.mixed ? Self.letters : String(localized: "demo_ws_letters")),
         Workspace(id: 2, name: String(localized: "demo_ws_home"))]
    }
    func models() async throws -> [String] { ["llama3.2:3b", "qwen3:8b"] }
    func chats(workspaceID: Int) async throws -> [ChatSummary] {
        workspaceID == 1 ? [ChatSummary(id: 42, title: title, createdAt: Self.day(-1))] : []
    }
    func session(chatID: Int) async throws -> ChatSession {
        // `-StarkDemoWriting YES`: the answer is still being written
        if UserDefaults.standard.bool(forKey: "StarkDemoWriting") {
            return ChatSession(chatID: 42, title: title, messages: [
                SessionMessage(role: "user", content: question),
                SessionMessage(role: "assistant", content: String(answer.prefix(60)), status: "generating"),
            ], generating: true, answerStatus: "generating")
        }
        return ChatSession(chatID: 42, title: title, messages: Self.memory.chat([
            SessionMessage(role: "user", content: question),
            SessionMessage(role: "assistant", content: full, sources: Self.photo ? Self.photoSources : AnswerSources(
                documents: Self.latin ? ["07_rechnung_de.txt", "electricity.pdf"] : ["electricity.pdf", "contract.pdf"],
                unverifiedQuotes: Self.unverified ? [String(localized: "demo_quote")] + (Self.mixed ? [Self.quote] : []) : [],
                // the first document with a passage, the other as an older PC sends it: its name only
                passages: [Self.latin ? "07_rechnung_de.txt" : "electricity.pdf": [Self.passage(of: answer)]])),
        ]))
    }

    /// what the user did in the demo, until the app or the demo ends: the reports of answers and further questions, so
    /// that every answer can be reported as on a PC. Nothing is written down.
    private static let memory = Memory()
    private final class Memory: @unchecked Sendable {
        private let lock = NSLock()
        private var reports: [Int: AnswerReport] = [:]
        private var asked: [(question: String, answer: String)] = []

        func chat(_ sample: [SessionMessage]) -> [SessionMessage] {
            lock.withLock {
                let more = asked.flatMap { [SessionMessage(role: "user", content: $0.question), SessionMessage(role: "assistant", content: $0.answer)] }
                return (sample + more).enumerated().map { i, message in
                    var message = message
                    message.id = i + 1
                    message.report = reports[i + 1]
                    return message
                }
            }
        }
        func report(_ id: Int, _ report: AnswerReport?) { lock.withLock { reports[id] = report } }
        func ask(_ question: String, answer: String) { lock.withLock { asked.append((question, answer)) } }
        /// a new chat shows the sample chat again
        func forget() { lock.withLock { reports = [:]; asked = [] } }
    }
    func reportAnswer(messageID: Int, report: AnswerReport?) async throws -> Reported {
        Self.memory.report(messageID, report)
        return .done
    }
    /// `-StarkDemoPhoto YES`: the answer was written from a photographed letter, and from the summary of another document
    private static var photo: Bool { UserDefaults.standard.bool(forKey: "StarkDemoPhoto") }
    private static let photoSources = AnswerSources(
        documents: ["letter.jpg (Image (OCR))", "contract.pdf (summary of the whole document)"], unverifiedQuotes: [], photoCheck: ["ws:1"])
    /// the sentence the sample answer quotes from the letter, or its last line
    static func passage(of answer: String) -> String {
        String(answer.split(separator: "\n").last ?? "").trimmingCharacters(in: CharacterSet(charactersIn: "> "))
    }
    /// `-StarkDemoUnverified YES`: the answer has a quotation that the documents do not hold, to look at its warning.
    /// Off by default, so the demo that a reviewer or a store picture shows has none.
    static var unverified: Bool { UserDefaults.standard.bool(forKey: "StarkDemoUnverified") || mixed }
    /// `-StarkDemoLevel manage`
    private var level: String { UserDefaults.standard.string(forKey: "StarkDemoLevel") ?? "work" }

    func home() async throws -> Home {
        try JSONDecoder().decode(Home.self, from: Data(#"""
        {"today":"\#(Self.day(0))","recent":[
        {"id":1,"filename":"reminder.pdf","sender":"Global Debt Recovery Services","letter_kind":"reminder","asked_amount":"148.90 GBP","suspicious":true},
        {"id":2,"filename":"water.png","sender":"\#(Self.mixed ? Self.city : Self.json("demo_sender_water"))","letter_kind":"invoice","letter_amount":"\#(Self.euros(63.40))","ai_note":true},
        {"id":3,"filename":"rent.pdf","sender":"\#(Self.json("demo_sender_housing"))","letter_kind":"rent_increase","letter_amount":"\#(Self.euros(812.40))"}]}
        """#.utf8))
    }
    func inboxCount() async throws -> Int { 3 }
    func pcStatus() async throws -> PCStatus {
        // `-StarkDemoPCOffline YES`: the privacy switch on the PC is not on "Connected"
        if UserDefaults.standard.bool(forKey: "StarkDemoPCOffline") { throw APIError(.pcOffline) }
        let now = Date().timeIntervalSince1970 * 1000
        return try JSONDecoder().decode(PCStatus.self, from: Data(#"""
        {"version":"\#(Self.pcVersion)","level":"\#(level)","backup":{"enabled":true,"lastSuccess":\#(now - 7_200_000),"nextDue":\#(now + 79_200_000)},"protection":{"enabled":true}}
        """#.utf8))
    }
    func engineStatus() async throws -> EngineStatus {
        try JSONDecoder().decode(EngineStatus.self, from: Data(#"{"text_model":{"name":"qwen3:8b","status":"online"}}"#.utf8))
    }
    func action(_ name: String) async throws -> Bool {
        try await Task.sleep(for: .seconds(1))
        return true
    }
    /// a demo text inside the JSON above (quotes and backslashes escaped)
    static func json(_ key: String.LocalizationValue) -> String {
        String(localized: key).replacingOccurrences(of: "\\", with: "\\\\").replacingOccurrences(of: "\"", with: "\\\"")
    }

    /// a day counted from today, as the PC writes it (yyyy-MM-dd): the demo's deadlines are always near
    static func day(_ offset: Int) -> String {
        let date = Calendar(identifier: .gregorian).date(byAdding: .day, value: offset, to: Date()) ?? Date()
        let f = DateFormatter()
        f.calendar = Calendar(identifier: .gregorian)
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd"
        return f.string(from: date)
    }

    func deadlines() async throws -> Deadlines {
        if Self.coldStart { throw APIError(.unreachable) }
        return try sampleDeadlines()
    }
    /// the demo plans nothing: its letters are samples
    func deadlinesAhead() async throws -> DeadlinesAhead? { nil }
    func sampleDeadlines() throws -> Deadlines {
        try JSONDecoder().decode(Deadlines.self, from: Data(#"""
        {"today":"\#(Self.day(0))","deadlines":[
        {"key":"a","date":"\#(Self.day(-10))","state":"overdue","days":-10,"sender":"\#(Self.mixed ? Self.city : Self.json("demo_sender_city"))","amount":"\#(Self.euros(35.00))","text":"\#(Self.json("demo_deadline_fine"))","filename":"fine.pdf"},
        {"key":"b","date":"\#(Self.day(0))","state":"today","days":0,"title":"\#(Self.json("demo_deadline_contract_title"))","text":"\#(Self.json("demo_deadline_contract"))"},
        {"key":"c","date":"\#(Self.day(3))","state":"soon","days":3,"sender":"\#(Self.json("demo_sender_tax"))","text":"\#(Self.json("demo_deadline_tax"))","filename":"tax.pdf"},
        {"key":"d","date":"\#(Self.day(Self.billDays))","state":"upcoming","days":\#(Self.billDays),"sender":"\#(Self.json("demo_sender_power"))","amount":"\#(Self.euros(52.40))","text":"\#(Self.json("demo_deadline_power"))","filename":"electricity.pdf"},
        {"key":"e","date":"\#(Self.day(-29))","state":"overdue","days":-29,"sender":"\#(Self.json("demo_sender_library"))","text":"\#(Self.json("demo_deadline_library"))","done":true}]}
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
    func transcribe(audio: Data, fileName: String, mimeType: String, uiLanguage: String?, phoneLanguages: String) async throws -> Transcription {
        try await Task.sleep(for: .seconds(2))
        // unsure of the language: the line "Written down as English." with "Change to German" shows in the demo
        return Transcription(text: String(localized: "demo_dictation"), language: L.language ?? "en", id: "demo")
    }
    func transcribeAgain(id: String, language: String) async throws -> Transcription {
        try await Task.sleep(for: .seconds(1))
        return Transcription(text: String(localized: "demo_dictation"), language: language, id: id)
    }
    func dictationDone(id: String, kept: Bool) async throws {}
    func setDeadlineDone(key: String, done: Bool) async throws {}
    func stopAnswer(requestID: String) async throws {}
    func deleteChat(chatID: Int) async throws {}
    func ask(_ request: ChatRequest, onChat: @Sendable (Int) -> Void, onText: @Sendable (String) -> Void) async throws -> Int {
        // `-StarkDemoSlowAnswer <seconds>`: the PC takes long until its first sign
        try await Task.sleep(for: .seconds(max(2, UserDefaults.standard.double(forKey: "StarkDemoSlowAnswer"))))
        // `-StarkDemoOffline YES`: the PC cannot be reached
        if Self.coldStart || UserDefaults.standard.bool(forKey: "StarkDemoOffline") { throw APIError(.unreachable) }
        onChat(42)
        for n in stride(from: 0, through: full.count, by: 8) {
            onText(String(full.prefix(n)))
            try await Task.sleep(for: .milliseconds(80))
        }
        onText(full)
        if request.chatID == nil { Self.memory.forget() } else { Self.memory.ask(request.message, answer: full) }
        return 42
    }
}
