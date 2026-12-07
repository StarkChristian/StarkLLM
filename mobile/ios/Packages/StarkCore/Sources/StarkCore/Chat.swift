import Foundation

// A chat as the PC keeps it and as the app shows it (Android: `Models.kt` and `ui/ChatUi.kt`).

/// What an answer says about its sources (backend: chat.py, _sources_used): the documents it used, and quotations that
/// are not in the documents. Anything unexpected in the PC's JSON means "no sources", never a chat that cannot be read.
public struct AnswerSources: Decodable, Equatable, Sendable {
    public var documents: [String]
    public var unverifiedQuotes: [String]

    public static let none = AnswerSources(documents: [], unverifiedQuotes: [])

    enum CodingKeys: String, CodingKey { case ws, kb, unverifiedQuotes = "unverified_quotes" }

    public init(documents: [String], unverifiedQuotes: [String]) {
        self.documents = documents
        self.unverifiedQuotes = unverifiedQuotes
    }

    public init(from decoder: Decoder) throws {
        guard let c = try? decoder.container(keyedBy: CodingKeys.self) else { self = .none; return }
        func strings(_ key: CodingKeys) -> [String] {
            ((try? c.decodeIfPresent([Lenient].self, forKey: key)) ?? []).compactMap(\.text)
        }
        var seen = Set<String>()
        documents = (strings(.ws) + strings(.kb)).map(Self.documentName).filter { !$0.isEmpty && seen.insert($0).inserted }
        unverifiedQuotes = strings(.unverifiedQuotes)
    }

    /// "folder/report.pdf (Chunk 3)" -> "report.pdf": the source line names documents, not search passages
    public static func documentName(_ label: String) -> String {
        let name = label.split(whereSeparator: { $0 == "/" || $0 == "\\" }).last.map(String.init) ?? ""
        return name.replacing(#/\s*\((Chunk|chunk|Abschnitt)\s*\d+\)\s*$/#, with: "").trimmingCharacters(in: .whitespacesAndNewlines)
    }

    /// an element of a list that should be text; another kind of value is skipped
    private struct Lenient: Decodable {
        let text: String?
        init(from decoder: Decoder) throws { text = try? decoder.singleValueContainer().decode(String.self) }
    }
}

public struct SessionMessage: Decodable, Equatable, Sendable {
    public var role: String
    public var content: String
    public var sources: AnswerSources
    /// complete, generating (being written now, not saved yet), stopped or error (docs/phone-answer-api.md); older PCs
    /// send none
    public var status: String

    enum CodingKeys: String, CodingKey { case role, content, sources, status }

    public init(role: String, content: String, sources: AnswerSources = .none, status: String = "complete") {
        (self.role, self.content, self.sources, self.status) = (role, content, sources, status)
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        role = try c.decode(String.self, forKey: .role)
        content = try c.value(.content, "")
        sources = (try? c.decodeIfPresent(AnswerSources.self, forKey: .sources)) ?? .none
        status = try c.value(.status, "complete")
    }
}

/// `GET /api/v1/chat/session/{id}`
public struct ChatSession: Decodable, Equatable, Sendable {
    public var chatID: Int
    public var title: String
    public var messages: [SessionMessage]
    /// an answer of this chat is being written
    public var generating: Bool
    /// the chat's latest answer: generating, complete, stopped, error; nil: the PC knows of no recent one
    public var answerStatus: String?
    /// the PC finishes and saves an answer by itself when the connection breaks; older PCs save what there was
    public var finishesAnswers: Bool

    enum CodingKeys: String, CodingKey { case chatID = "chat_id", title, messages, generating, answerStatus = "answer_status" }

    public init(chatID: Int, title: String = "", messages: [SessionMessage] = [], generating: Bool = false,
                answerStatus: String? = nil, finishesAnswers: Bool = true) {
        (self.chatID, self.title, self.messages) = (chatID, title, messages)
        (self.generating, self.answerStatus, self.finishesAnswers) = (generating, answerStatus, finishesAnswers)
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        chatID = try c.decode(Int.self, forKey: .chatID)
        title = try c.value(.title, "")
        messages = try c.value(.messages, [])
        generating = try c.value(.generating, false)
        answerStatus = try c.decodeIfPresent(String.self, forKey: .answerStatus)
        finishesAnswers = c.contains(.generating)
    }

    /// the questions and answers (not the system's and the tools' messages)
    public var lines: [ChatLine] {
        messages.filter { $0.role == "user" || $0.role == "assistant" }
            .map { ChatLine(role: $0.role, text: $0.content, sources: $0.sources, streaming: $0.status == "generating",
                            failed: $0.status == "error", stopped: $0.status == "stopped") }
    }
}

/// One line of the chat as the app shows it
public struct ChatLine: Equatable, Sendable {
    public var role: String
    public var text: String
    public var sources: AnswerSources
    public var streaming: Bool
    public var failed: Bool
    public var stopped: Bool

    public init(role: String, text: String, sources: AnswerSources = .none, streaming: Bool = false, failed: Bool = false,
                stopped: Bool = false) {
        (self.role, self.text, self.sources, self.streaming, self.failed) = (role, text, sources, streaming, failed)
        self.stopped = stopped
    }

    public var isQuestion: Bool { role == "user" }
}

/// The engine names a source "file (locator)" in English: "letter.pdf (Page 2 (OCR))", "IMG_1.jpg (Image (OCR))",
/// "notes.md (Chunk 3)", "talk.m4a (Time 00:01:05)". The app shows the locator in its own language (as on the PC).
public struct SourceLabel: Equatable, Sendable {
    public enum Place: Equatable, Sendable { case page(String), photo, part(String), time(String), other(String) }
    public enum How: Equatable, Sendable { case ocr, vision }

    public var file: String
    public var place: Place?
    public var how: How?

    public init(_ label: String) {
        let trimmed = label.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let m = trimmed.wholeMatch(of: #/(.*?\.[A-Za-z0-9]{1,8})\s*\((.*)\)\s*/#) else {
            file = label
            return
        }
        file = String(m.1)
        var rest = m.2.trimmingCharacters(in: .whitespaces)
        if let h = rest.wholeMatch(of: #/(.*?)\s*\((OCR|Vision)\)/#) {
            how = h.2 == "OCR" ? .ocr : .vision
            rest = String(h.1)
        }
        if let p = rest.wholeMatch(of: #/Page (\d+)/#) { place = .page(String(p.1)) }
        else if rest == "Image" { place = .photo }
        else if let c = rest.wholeMatch(of: #/Chunk (\d+)/#) { place = .part(String(c.1)) }
        else if let t = rest.wholeMatch(of: #/Time (\d{2}:\d{2}:\d{2})/#) { place = .time(String(t.1)) }
        else { place = .other(rest) }
    }
}

/// Whether a text reads from right to left: its first letter decides (an answer may be in another language than the app)
public func readsRightToLeft(_ text: String) -> Bool {
    guard let first = text.unicodeScalars.first(where: { $0.properties.isAlphabetic }) else { return false }
    return (0x0590...0x08FF).contains(first.value) || (0xFB1D...0xFDFF).contains(first.value) || (0xFE70...0xFEFF).contains(first.value)
}
