import Foundation

// A chat as the PC keeps it and as the app shows it (Android: `Models.kt` and `ui/ChatUi.kt`).

/// What an answer says about its sources (backend: chat.py, _sources_used): the documents it used, and quotations that
/// are not in the documents. Anything unexpected in the PC's JSON means "no sources", never a chat that cannot be read.
public struct AnswerSources: Decodable, Equatable, Sendable {
    /// a document the answer used, and the passages it was written from, word for word; a PC that sends none leaves them empty
    public struct Document: Equatable, Identifiable, Sendable {
        /// its place in the list: two documents can have the same name
        public let id: Int
        public var name: String
        public var passages: [String] = []
    }
    public var documents: [Document]
    public var unverifiedQuotes: [String]
    /// the pictures the figures of the answer may come from, as the PC names them (backend: photo_check.py); an older PC sends none
    public var photoCheck: [String] = []
    /// one of its documents was read from a photo or a scan: "letter.pdf (Page 2 (OCR))", "IMG_1.jpg (Image (Vision))"
    public var fromPicture: Bool { documents.contains { $0.name.contains(#/\((OCR|Vision)\)\)?$/#) } }
    public var hasPassages: Bool { documents.contains { !$0.passages.isEmpty } }

    public static let none = AnswerSources(documents: [], unverifiedQuotes: [])

    enum CodingKeys: String, CodingKey { case ws, kb, evidence, unverifiedQuotes = "unverified_quotes", photoCheck = "photo_check" }

    public init(documents: [String], unverifiedQuotes: [String], passages: [String: [String]] = [:], photoCheck: [String] = []) {
        self.documents = documents.enumerated().map { Document(id: $0, name: $1, passages: passages[$1] ?? []) }
        self.unverifiedQuotes = unverifiedQuotes
        self.photoCheck = photoCheck
    }

    /// The answers of a chat that show "Read from a picture: please check ...": the first one about a picture, not every
    /// further one, as on the PC (frontend/src/utils/photoCheck.js). One line stands for all pictures of its answer.
    public static func photoCheckRows(_ lines: [ChatLine]) -> Set<Int> {
        var told: Set<String> = []
        return Set(lines.indices.filter { i in
            let new = lines[i].isQuestion ? [] : Set(lines[i].sources.photoCheck).subtracting(told)
            told.formUnion(new)
            return !new.isEmpty
        })
    }

    public init(from decoder: Decoder) throws {
        guard let c = try? decoder.container(keyedBy: CodingKeys.self) else { self = .none; return }
        func strings(_ key: CodingKeys) -> [String] {
            ((try? c.decodeIfPresent([Lenient].self, forKey: key)) ?? []).compactMap(\.text)
        }
        documents = []
        unverifiedQuotes = strings(.unverifiedQuotes)
        photoCheck = strings(.photoCheck).filter { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        // the PC lists everything it searched; only what belongs to a document the answer used is kept. Its passages
        // have the label of one place ("report.pdf (Chunk 3)"): those of another place of the same file are not shown
        let evidence = (try? c.decodeIfPresent([Evidence].self, forKey: .evidence)) ?? []
        // which document of the PC an entry is, where the PC says it
        var numbers: [Int: String] = [:]
        for (scope, label) in strings(.ws).map({ ("ws", $0) }) + strings(.kb).map({ ("kb", $0) }) {
            let name = Self.documentName(label)
            if name.isEmpty { continue }
            let found = evidence.filter { ($0.ui ?? $0.label) == label || $0.label == label }.filter { $0.scope == nil || $0.scope == scope }
            let number = found.lazy.compactMap(\.document).first.map { scope + $0 }
            // without a number the name decides: it joins the document of that name, if there is one
            let same = documents.filter { $0.name == name }
            let at: Int
            if let known = same.first(where: { number == nil || numbers[$0.id] == number }) ?? same.first(where: { numbers[$0.id] == nil }) {
                at = known.id
            } else {
                at = documents.count
                documents.append(Document(id: at, name: name))
            }
            if let number { numbers[at] = number }
            for text in found.flatMap(\.passages) where !text.isEmpty && !documents[at].passages.contains(text) { documents[at].passages.append(text) }
        }
    }

    /// one source of the PC's list; anything odd in it counts as missing
    private struct Evidence: Decodable {
        var label, ui, scope, document: String?
        var passages: [String] = []
        enum CodingKeys: String, CodingKey { case label, ui, scope, passages, document = "document_id" }
        init(from decoder: Decoder) throws {
            guard let c = try? decoder.container(keyedBy: CodingKeys.self) else { return }
            label = try? c.decodeIfPresent(String.self, forKey: .label)
            ui = try? c.decodeIfPresent(String.self, forKey: .ui)
            scope = try? c.decodeIfPresent(String.self, forKey: .scope)
            document = (try? c.decodeIfPresent(Int.self, forKey: .document)).flatMap { $0 }.map(String.init)
                ?? (try? c.decodeIfPresent(String.self, forKey: .document)).flatMap { $0 }
            passages = ((try? c.decodeIfPresent([Lenient].self, forKey: .passages)) ?? [])
                .compactMap { $0.text?.trimmingCharacters(in: .whitespacesAndNewlines) }
        }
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

/// "Report this answer": the user's mark on an answer, kept on the PC with the answer (backend: answer_reports.py)
public struct AnswerReport: Codable, Equatable, Sendable {
    public static let reasons = ["offensive", "wrong", "other"]
    /// the PC counts code points and refuses more
    public static let maxNote = 500

    public var reason: String
    public var note: String?

    /// a note that is too long is cut; an empty one is none
    public init(reason: String, note: String? = nil) {
        let text = Self.cut((note ?? "").trimmingCharacters(in: .whitespacesAndNewlines))
        (self.reason, self.note) = (reason, text.isEmpty ? nil : text)
    }

    /// The start of a text with at most `limit` Unicode scalars, as the PC counts them, and never half of a character:
    /// one emoji or one Devanagari syllable can be several scalars, so `prefix` would let too much through.
    public static func cut(_ text: String, limit: Int = maxNote) -> String {
        guard text.unicodeScalars.count > limit else { return text }
        var end = text.startIndex, count = 0
        for i in text.indices {
            count += text[i].unicodeScalars.count
            if count > limit { break }
            end = text.index(after: i)
        }
        return String(text[..<end])
    }
}

public struct SessionMessage: Decodable, Equatable, Sendable {
    /// the PC's number of the message; an older PC sends none
    public var id: Int?
    public var role: String
    public var content: String
    public var sources: AnswerSources
    /// complete, generating (being written now), stopped, error, or incomplete (the PC was closed, or the connection
    /// ended, while it was written); the PC sends null for a whole one
    public var status: String
    /// the PC says how its answers ended; older ones send no status at all
    public var saysHowItEnded: Bool
    /// the user reported this answer
    public var report: AnswerReport?

    enum CodingKeys: String, CodingKey { case id, role, content, sources, status, report }

    public init(id: Int? = nil, role: String, content: String, sources: AnswerSources = .none, status: String = "complete",
                saysHowItEnded: Bool = true, report: AnswerReport? = nil) {
        (self.id, self.report) = (id, report)
        (self.role, self.content, self.sources, self.status) = (role, content, sources, status)
        self.saysHowItEnded = saysHowItEnded
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        // both are extras: anything odd in them is "none", never a chat that cannot be read
        id = (try? c.decodeIfPresent(Int.self, forKey: .id)) ?? nil
        report = (try? c.decodeIfPresent(AnswerReport.self, forKey: .report)) ?? nil
        role = try c.decode(String.self, forKey: .role)
        content = try c.value(.content, "")
        sources = (try? c.decodeIfPresent(AnswerSources.self, forKey: .sources)) ?? .none
        status = try c.value(.status, "complete")
        saysHowItEnded = c.contains(.status)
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
    /// the PC says how an answer ended, so one that was cut off on the way may be whole there; older PCs save what there
    /// was and do not say that it is not all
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
        // today's PC says it only with the message itself
        generating = try c.value(.generating, messages.last?.status == "generating")
        answerStatus = try c.decodeIfPresent(String.self, forKey: .answerStatus)
        finishesAnswers = c.contains(.generating) || messages.last?.saysHowItEnded == true
    }

    /// how the chat's newest answer stands; a question without an answer has failed (Android: `statusOf`)
    public var ending: AnswerEnding {
        if generating { return .writing }
        guard let last = lines.last else { return .whole }
        if last.isQuestion { return answerStatus == "stopped" ? .stopped : .failed }
        return last.streaming ? .writing : last.failed ? .failed : last.stopped ? .stopped : last.incomplete ? .incomplete : .whole
    }

    /// the questions and answers (not the system's and the tools' messages)
    public var lines: [ChatLine] {
        messages.filter { $0.role == "user" || $0.role == "assistant" }
            .map {
                // stopped before its first word: the PC keeps an English mark, the app says it in its own language
                let mark = $0.role == "assistant" && $0.content.trimmingCharacters(in: .whitespacesAndNewlines) == Self.stoppedMark
                return ChatLine(role: $0.role, text: mark ? "" : $0.content, sources: $0.sources, streaming: $0.status == "generating",
                                failed: $0.status == "error", stopped: mark || $0.status == "stopped", incomplete: !mark && $0.status == "incomplete",
                                id: $0.id, report: $0.report)
            }
    }

    /// backend: answer_runs.py, STOPPED_MARK
    static let stoppedMark = "*[Generation stopped]*"
}

/// How an answer ended, or that it is still being written
public enum AnswerEnding: Equatable, Sendable { case whole, writing, stopped, failed, incomplete }

/// One line of the chat as the app shows it
public struct ChatLine: Equatable, Sendable {
    public var role: String
    public var text: String
    public var sources: AnswerSources
    public var streaming: Bool
    public var failed: Bool
    public var stopped: Bool
    /// the PC was closed, or the connection ended, while it was written
    public var incomplete: Bool
    /// the PC's number of the message; none while it is being written, and from an older PC
    public var id: Int?
    public var report: AnswerReport?

    public init(role: String, text: String, sources: AnswerSources = .none, streaming: Bool = false, failed: Bool = false,
                stopped: Bool = false, incomplete: Bool = false, id: Int? = nil, report: AnswerReport? = nil) {
        (self.id, self.report) = (id, report)
        (self.role, self.text, self.sources, self.streaming, self.failed) = (role, text, sources, streaming, failed)
        (self.stopped, self.incomplete) = (stopped, incomplete)
    }

    public var isQuestion: Bool { role == "user" }
    public var reported: Bool { report != nil }
}

/// The engine names a source "file (locator)" in English: "letter.pdf (Page 2 (OCR))", "IMG_1.jpg (Image (OCR))",
/// "notes.md (Chunk 3)", "talk.m4a (Time 00:01:05)". The app shows the locator in its own language (as on the PC).
public struct SourceLabel: Equatable, Sendable {
    public enum Place: Equatable, Sendable { case page(String), photo, part(String), time(String), slide(String), sheet(String), section(String), chapter(String), summary, other(String) }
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
        else if rest == "summary of the whole document" { place = .summary }
        else if let c = rest.wholeMatch(of: #/Chunk (\d+)/#) { place = .part(String(c.1)) }
        else if let t = rest.wholeMatch(of: #/Time (\d{2}:\d{2}:\d{2})/#) { place = .time(String(t.1)) }
        else if let s = rest.wholeMatch(of: #/Slide (\d+)/#) { place = .slide(String(s.1)) }
        // the heading of the document, then the number of the piece, which says nothing to a person
        else if let n = rest.wholeMatch(of: #/(Sheet|Section|Chapter):? '(.*)'(?: \(chunk \d+\)|,? Chunk \d+)?/#) {
            let name = String(n.2)
            place = n.1 == "Sheet" ? .sheet(name) : n.1 == "Section" ? .section(name) : .chapter(name)
        } else { place = .other(rest) }
    }
}

/// Whether a text reads from right to left: its first letter decides (an answer may be in another language than the app)
public func readsRightToLeft(_ text: String) -> Bool {
    guard let first = text.unicodeScalars.first(where: { $0.properties.isAlphabetic }) else { return false }
    return (0x0590...0x08FF).contains(first.value) || (0xFB1D...0xFDFF).contains(first.value) || (0xFE70...0xFEFF).contains(first.value)
}
