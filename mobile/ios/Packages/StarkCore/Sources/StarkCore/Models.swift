import Foundation

// The JSON of the phone link (desktop/phonelink.js) and the engine calls it allows. Fields the PC may leave out get the
// same defaults as in the Android app (`Models.kt`); unknown fields are ignored.

/// the header that carries the device token
public let deviceHeader = "X-StarkLLM-Device"
/// on hello: the next certificate this phone has stored, so the PC knows that it may change to it
public let nextPinHeader = "X-StarkLLM-Next-Pin"

extension KeyedDecodingContainer {
    func value<T: Decodable>(_ key: Key, _ fallback: T) throws -> T {
        try decodeIfPresent(T.self, forKey: key) ?? fallback
    }

    /// A warning of the PC: one that is there but neither true, false nor null (a newer PC) counts as set. Warn rather
    /// than be silent.
    func warningFlag(_ key: Key) -> Bool {
        guard contains(key), (try? decodeNil(forKey: key)) != true else { return false }
        return (try? decode(Bool.self, forKey: key)) ?? true
    }
}

public struct PairRequest: Codable, Equatable, Sendable {
    public var code: String
    public var name: String
    /// the earlier pairing of this phone with the same PC: the PC replaces it instead of listing the phone twice
    public var replaces: String?
    public var replacesToken: String?
    /// for the code both screens show while the person at the PC decides (`PairMatch`); an older PC ignores it
    public var nonce: String?

    enum CodingKeys: String, CodingKey { case code, name, replaces, replacesToken = "replaces_token", nonce }

    public init(code: String, name: String, replaces: String? = nil, replacesToken: String? = nil, nonce: String? = nil) {
        self.code = code
        self.name = name
        self.replaces = replaces
        self.replacesToken = replacesToken
        self.nonce = nonce
    }

    // explicitNulls = false on Android: absent fields are left out, not sent as null
    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(code, forKey: .code)
        try c.encode(name, forKey: .name)
        try c.encodeIfPresent(replaces, forKey: .replaces)
        try c.encodeIfPresent(replacesToken, forKey: .replacesToken)
        try c.encodeIfPresent(nonce, forKey: .nonce)
    }
}

public struct PairResponse: Decodable, Equatable, Sendable {
    public var deviceID: String
    public var token: String
    public var pcName: String
    public var version: String
    public var level: String

    enum CodingKeys: String, CodingKey { case deviceID = "device_id", token, pcName = "pc_name", version, level }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        deviceID = try c.decode(String.self, forKey: .deviceID)
        token = try c.decode(String.self, forKey: .token)
        pcName = PairingInfo.cleanName(try c.value(.pcName, ""))
        version = try c.value(.version, "")
        level = try c.value(.level, "work")
    }
}

public struct Hello: Decodable, Equatable, Sendable {
    public var pcName: String
    public var version: String
    public var deviceID: String
    public var signedIn: Bool
    /// what this phone may do, set on the PC: ask, work or manage; older PCs send none (= work)
    public var level: String
    /// this answer came through the StarkLLM relay (2.6)
    public var viaRelay: Bool
    /// the way this answer came: "home", "direct" or "relay" (2.7; older PCs send only via_relay)
    public var via: String
    /// what this PC does for a phone beyond the basics; a PC that sends none offers none of it
    public var features: [String]
    /// the PC searches the web for a question of this phone; an older one drops `use_web_search` without a word
    public var searchesWeb: Bool { features.contains("web_search") }
    /// the PC keeps the user's reports of its answers ("Report this answer")
    public var keepsReports: Bool { features.contains("answer_reports") }
    /// the fingerprint of the PC's next certificate, while it has one ready; "" when it sent something unusable
    public var nextPin: String?
    /// the day the PC means to change to it: information only, the phone decides nothing by its own clock
    public var pinSwitch: String?
    /// the id this PC has at the relay now (2.10; older PCs send none, then the one of the pairing code stays)
    public var relayID: String?
    /// the address of the relay, named with `relay_id`: only a pairing without a relay takes it (PhoneLink.hello)
    public var relayURL: String?

    enum CodingKeys: String, CodingKey {
        case pcName = "pc_name", version, deviceID = "device_id", signedIn = "signed_in", level, viaRelay = "via_relay", via, features
        case nextPin = "next_pin", pinSwitch = "pin_switch", relayID = "relay_id", relayURL = "relay_url"
    }

    public init(pcName: String = "", version: String = "", deviceID: String = "", signedIn: Bool = false,
                level: String = "work", viaRelay: Bool = false, via: String = "", features: [String] = [],
                nextPin: String? = nil, pinSwitch: String? = nil, relayID: String? = nil, relayURL: String? = nil) {
        (self.pcName, self.version, self.deviceID, self.signedIn) = (pcName, version, deviceID, signedIn)
        (self.level, self.viaRelay, self.via, self.features) = (level, viaRelay, via, features)
        (self.nextPin, self.pinSwitch, self.relayID, self.relayURL) = (nextPin, pinSwitch, relayID, relayURL)
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        self.init(pcName: try c.value(.pcName, ""), version: try c.value(.version, ""),
                  deviceID: try c.value(.deviceID, ""), signedIn: try c.value(.signedIn, false),
                  level: try c.value(.level, "work"), viaRelay: try c.value(.viaRelay, false), via: try c.value(.via, ""),
                  features: try c.value(.features, []),
                  // something that is no text: the hello itself is still good
                  nextPin: c.contains(.nextPin) && (try? c.decodeNil(forKey: .nextPin)) != true
                      ? (try? c.decode(String.self, forKey: .nextPin)) ?? "" : nil,
                  pinSwitch: try? c.decode(String.self, forKey: .pinSwitch),
                  // one that is no relay id is left out: the hello itself is still good
                  relayID: (try? c.decodeIfPresent(String.self, forKey: .relayID)).flatMap { $0 }.flatMap { Relay.isValidID($0) ? $0 : nil },
                  relayURL: (try? c.decodeIfPresent(String.self, forKey: .relayURL)).flatMap { $0 }.flatMap { Relay.isValidURL($0) ? $0 : nil })
    }

    /// the way this answer came, for the top bar ("Connected · away · direct")
    public var route: Route {
        if via == "direct" { return .direct }
        if via == "relay" || viaRelay { return .relay }
        return .home
    }
}

public struct Workspace: Codable, Hashable, Identifiable, Sendable {
    public var id: Int
    public var name: String

    public init(id: Int, name: String) {
        self.id = id
        self.name = name
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(Int.self, forKey: .id)
        name = try c.value(.name, "")
    }
}

public struct ChatSummary: Decodable, Equatable, Identifiable, Sendable {
    public var id: Int
    public var title: String
    public var pinned: Bool
    public var createdAt: String

    enum CodingKeys: String, CodingKey { case id, title, pinned = "is_pinned", createdAt = "created_at" }

    public init(id: Int, title: String, pinned: Bool = false, createdAt: String = "") {
        (self.id, self.title, self.pinned, self.createdAt) = (id, title, pinned, createdAt)
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(Int.self, forKey: .id)
        title = try c.value(.title, "")
        pinned = try c.value(.pinned, false)
        createdAt = try c.value(.createdAt, "")
    }
}

public struct Deadline: Codable, Equatable, Sendable {
    public var key: String
    public var date: String
    public var kind: String
    public var amount: String?
    public var sender: String?
    public var title: String?
    public var filename: String?
    public var text: String
    public var days: Int
    /// overdue, today, soon, upcoming: the PC's state at the time; the phone counts days and state itself from `date` (`onDay`)
    public var state: String
    public var done: Bool
    public var workspaceID: Int?

    enum CodingKeys: String, CodingKey {
        case key, date, kind, amount, sender, title, filename, text, days, state, done, workspaceID = "workspace_id"
    }

    /// a deadline with what counting and ordering need (the widget's lines)
    public init(key: String, date: String, days: Int = 0, state: String = "upcoming") {
        self.key = key
        self.date = date
        kind = "deadline"
        text = ""
        self.days = days
        self.state = state
        done = false
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        key = try c.decode(String.self, forKey: .key)
        date = try c.decode(String.self, forKey: .date)
        kind = try c.value(.kind, "deadline")
        amount = try c.decodeIfPresent(String.self, forKey: .amount)
        sender = try c.decodeIfPresent(String.self, forKey: .sender)
        title = try c.decodeIfPresent(String.self, forKey: .title)
        filename = try c.decodeIfPresent(String.self, forKey: .filename)
        text = try c.value(.text, "")
        days = try c.value(.days, 0)
        state = try c.value(.state, "upcoming")
        done = try c.value(.done, false)
        workspaceID = try c.decodeIfPresent(Int.self, forKey: .workspaceID)
    }
}

public struct Deadlines: Decodable, Equatable, Sendable {
    public var today: String
    public var deadlines: [Deadline]

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        today = try c.value(.today, "")
        deadlines = try c.value(.deadlines, [])
    }

    enum CodingKeys: String, CodingKey { case today, deadlines }
}

public struct RecentDocument: Decodable, Equatable, Identifiable, Sendable {
    public var id: Int
    public var filename: String
    public var workspace: String?
    public var workspaceID: Int?
    public var added: String?
    public var sender: String?
    public var letterKind: String?
    public var askedAmount: String?
    public var letterAmount: String?
    /// the PC found signs of a scam: shown with a warning and without its amount
    public var suspicious: Bool
    /// the letter contains a hidden note to AI assistants, which the PC ignored
    public var aiNote: Bool

    enum CodingKeys: String, CodingKey {
        case id, filename, workspace, workspaceID = "workspace_id", added, sender, letterKind = "letter_kind"
        case askedAmount = "asked_amount", letterAmount = "letter_amount", suspicious, aiNote = "ai_note"
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(Int.self, forKey: .id)
        filename = try c.value(.filename, "")
        workspace = try c.decodeIfPresent(String.self, forKey: .workspace)
        workspaceID = try c.decodeIfPresent(Int.self, forKey: .workspaceID)
        added = try c.decodeIfPresent(String.self, forKey: .added)
        sender = try c.decodeIfPresent(String.self, forKey: .sender)
        letterKind = try c.decodeIfPresent(String.self, forKey: .letterKind)
        askedAmount = try c.decodeIfPresent(String.self, forKey: .askedAmount)
        letterAmount = try c.decodeIfPresent(String.self, forKey: .letterAmount)
        suspicious = c.warningFlag(.suspicious)
        aiNote = c.warningFlag(.aiNote)
    }
}

public struct Home: Decodable, Equatable, Sendable {
    public var today: String
    public var recent: [RecentDocument]

    enum CodingKeys: String, CodingKey { case today, recent }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        today = try c.value(.today, "")
        // row by row: a document that cannot be read must not take away the others and their warnings
        recent = try c.value(.recent, [Row]()).compactMap(\.document)
    }
}

private struct Row: Decodable {
    let document: RecentDocument?
    init(from decoder: Decoder) throws { document = try? RecentDocument(from: decoder) }
}

public struct InboxCount: Decodable, Sendable {
    public var newCount: Int
    enum CodingKeys: String, CodingKey { case newCount = "new_count" }
    public init(from decoder: Decoder) throws {
        newCount = try decoder.container(keyedBy: CodingKeys.self).value(.newCount, 0)
    }
}

public struct ModelList: Decodable, Sendable {
    public var models: [String]
    enum CodingKeys: String, CodingKey { case models }
    public init(from decoder: Decoder) throws {
        models = try decoder.container(keyedBy: CodingKeys.self).value(.models, [])
    }
}

/// What the PC wrote down from a recording. A PC from before sends only `text`.
public struct Transcription: Decodable, Equatable, Sendable {
    public var text: String
    /// the language it was written down in (a code such as "fa")
    public var language: String?
    /// the PC was not sure of the language
    public var uncertain: Bool
    /// the language is none of the user's languages
    public var outside: Bool
    /// other languages of the user it may be written down in
    public var alternatives: [String]
    /// the recording the PC keeps for a while (to write it down again); nil when it keeps none
    public var id: String?
    public var empty: Bool
    /// why it is empty: "no_speech" or "unclear"
    public var reason: String?

    enum CodingKeys: String, CodingKey { case text, language, uncertain, outside, alternatives, id, empty, reason }

    public init(text: String, language: String? = nil, uncertain: Bool = false, outside: Bool = false,
                alternatives: [String] = [], id: String? = nil, empty: Bool = false, reason: String? = nil) {
        (self.text, self.language, self.uncertain, self.outside, self.alternatives, self.id, self.empty, self.reason)
            = (text, language, uncertain, outside, alternatives, id, empty, reason)
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        text = try c.value(.text, "")
        language = try c.value(.language, String?.none)
        uncertain = try c.value(.uncertain, false)
        outside = try c.value(.outside, false)
        alternatives = try c.value(.alternatives, [String]())
        id = try c.value(.id, String?.none)
        empty = try c.value(.empty, text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
        reason = try c.value(.reason, String?.none)
    }

    /// another language is offered after every dictation for which the PC names one, also when it was sure
    public var offersChange: Bool { id != nil && !alternatives.isEmpty }

    /// Whether a dictated text is still (mostly) in the question that is sent: at least 60 % of its words. Small
    /// corrections do not matter; a text that was deleted or rewritten does. (Android: `dictationKept`.)
    public static func kept(question: String, dictated: String) -> Bool {
        func words(_ s: String) -> [String] {
            s.lowercased().components(separatedBy: CharacterSet.whitespacesAndNewlines.union(.punctuationCharacters)).filter { !$0.isEmpty }
        }
        let said = words(dictated)
        guard !said.isEmpty else { return false }
        let sent = Set(words(question))
        return said.count { sent.contains($0) } * 10 >= said.count * 6
    }

    /// The same recording written down again: the new text takes the place of the old one; typed text is never lost.
    public static func replaced(in text: String, before: String, after: String) -> String {
        let old = before.trimmingCharacters(in: .whitespacesAndNewlines), new = after.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !old.isEmpty, let range = text.range(of: old, options: .backwards) else {
            return [text.trimmingCharacters(in: .whitespacesAndNewlines), new].filter { !$0.isEmpty }.joined(separator: " ")
        }
        return text.replacingCharacters(in: range, with: new)
    }
}

public struct NewChat: Decodable, Equatable, Sendable {
    public var id: Int
    public var title: String
    enum CodingKeys: String, CodingKey { case id, title }
    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.decode(Int.self, forKey: .id)
        title = try c.value(.title, "")
    }
}

public struct UploadResult: Decodable, Equatable, Sendable {
    public var id: Int
    public var filename: String
    public var status: String
    /// why the PC could not read it, as a code (2.10; an older PC sends none): docs/android-companion.md
    public var reason: String?
    /// re-indexing on the PC helps
    public var reindexHelps: Bool
    enum CodingKeys: String, CodingKey { case id, filename, status, reason, reindexHelps = "reindex_helps" }

    public init(id: Int, filename: String = "", status: String, reason: String? = nil, reindexHelps: Bool = false) {
        (self.id, self.filename, self.status) = (id, filename, status)
        (self.reason, self.reindexHelps) = (reason, reindexHelps)
    }

    /// nil while the PC is still reading the document, else whether it could
    public var readable: Bool? {
        switch status {
        case "indexed": true
        case "failed", "missing": false
        default: nil
        }
    }
    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        id = try c.value(.id, 0)
        filename = try c.value(.filename, "")
        status = try c.value(.status, "")
        // something else than expected: the document's status is still good
        reason = try? c.decode(String.self, forKey: .reason)
        reindexHelps = (try? c.decode(Bool.self, forKey: .reindexHelps)) ?? false
    }
}

public struct DoneRequest: Encodable, Sendable {
    public var key: String
    public var done: Bool
    public init(key: String, done: Bool) {
        self.key = key
        self.done = done
    }
}

public struct ActionResult: Decodable, Sendable {
    public var ok: Bool
    public var action: String
    enum CodingKeys: String, CodingKey { case ok, action }
    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        ok = try c.value(.ok, false)
        action = try c.value(.action, "")
    }
}

/// `POST /api/v1/chat/`: the answer is a plain text stream; the chat's id comes in the `X-Chat-ID` header
public struct ChatRequest: Encodable, Equatable, Sendable {
    public var workspaceID: Int
    public var chatID: Int?
    public var message: String
    public var stream: Bool
    public var language: String?
    public var model: String?
    public var useKnowledgeBase: Bool
    /// sent only when it is on: a PC that does not offer it never gets the field
    public var useWebSearch: Bool
    /// an id this app makes up for the question: Stop names it (docs/android-companion.md, "Stop")
    public var requestID: String?
    /// the documents attached in this chat since its last answer: the PC looks at them first. Left out when there are none.
    public var freshDocumentIDs: [Int]?

    enum CodingKeys: String, CodingKey {
        case workspaceID = "workspace_id", chatID = "chat_id", message, stream, language, model
        case freshDocumentIDs = "fresh_document_ids"
        case useKnowledgeBase = "use_knowledge_base", useWebSearch = "use_web_search", requestID = "request_id"
    }

    public init(workspaceID: Int, chatID: Int? = nil, message: String, stream: Bool = true, language: String? = nil,
                model: String? = nil, useKnowledgeBase: Bool = false, useWebSearch: Bool = false, requestID: String? = nil,
                freshDocumentIDs: [Int]? = nil) {
        (self.requestID, self.freshDocumentIDs) = (requestID, freshDocumentIDs)
        (self.workspaceID, self.chatID, self.message, self.stream) = (workspaceID, chatID, message, stream)
        (self.language, self.model, self.useKnowledgeBase, self.useWebSearch) = (language, model, useKnowledgeBase, useWebSearch)
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: CodingKeys.self)
        try c.encode(workspaceID, forKey: .workspaceID)
        try c.encodeIfPresent(chatID, forKey: .chatID)
        try c.encode(message, forKey: .message)
        try c.encode(stream, forKey: .stream)
        try c.encodeIfPresent(language, forKey: .language)
        try c.encodeIfPresent(model, forKey: .model)
        try c.encode(useKnowledgeBase, forKey: .useKnowledgeBase)
        if useWebSearch { try c.encode(true, forKey: .useWebSearch) }
        try c.encodeIfPresent(requestID, forKey: .requestID)
        if let ids = freshDocumentIDs, !ids.isEmpty { try c.encode(ids, forKey: .freshDocumentIDs) }
    }
}

/// `POST /api/v1/chat/stop`
public struct StopRequest: Encodable, Equatable, Sendable {
    public var requestID: String
    enum CodingKeys: String, CodingKey { case requestID = "request_id" }
    public init(requestID: String) { self.requestID = requestID }
}

/// The models the phone offers: not embedding models (they cannot answer), and not Ollama's cloud models, which run on
/// Ollama's servers: a question from the phone would leave the home (backend/app/core/netguard.py is_cloud_model).
public func isChatModel(_ name: String) -> Bool {
    !name.lowercased().contains("embed") && !isCloudModel(name)
}

/// The same rule as is_cloud_model in backend/app/core/netguard.py: "gpt-oss:120b-cloud", "kimi-k2:1t-cloud", "x:cloud"
public func isCloudModel(_ name: String) -> Bool {
    let n = name.lowercased()
    guard !n.isEmpty else { return false }
    let afterSlash = n.split(separator: "/", omittingEmptySubsequences: false).last.map(String.init) ?? n
    let afterColon = n.split(separator: ":", omittingEmptySubsequences: false).last.map(String.init) ?? n
    return n.hasSuffix(":cloud") || n.hasSuffix("-cloud") || afterSlash.contains(":cloud") || afterColon.contains("-cloud")
}
