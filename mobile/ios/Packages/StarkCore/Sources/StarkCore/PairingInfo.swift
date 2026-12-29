import Foundation

/// The content of the pairing QR code that StarkLLM on the PC shows (Settings › Phone, `desktop/phonelink.js`):
/// `starkllm://pair?v=1&n=<PC name>&a=<addresses>&p=<port>&f=<certificate fingerprint>&c=<one-time code>`
/// and, from 2.6, `&r=<relay wss://...>&i=<the PC's relay id>` for phones away from home (docs/phone-away.md).
/// The same checks as the Android app's `PairingInfo.kt`.
public struct PairingInfo: Equatable, Sendable {
    public let pcName: String
    public let addresses: [String]
    public let port: Int
    public let fingerprint: String
    public let code: String
    public let relayURL: String?
    public let relayID: String?

    public init(pcName: String, addresses: [String], port: Int, fingerprint: String, code: String,
                relayURL: String? = nil, relayID: String? = nil) {
        self.pcName = pcName
        self.addresses = addresses
        self.port = port
        self.fingerprint = fingerprint
        self.code = code
        self.relayURL = relayURL
        self.relayID = relayID
    }

    /// nil when the text is not a StarkLLM pairing code (any other QR code the camera sees).
    public static func parse(_ text: String) -> PairingInfo? {
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let schemeEnd = trimmed.range(of: "://") else { return nil }
        guard trimmed[..<schemeEnd.lowerBound].lowercased() == "starkllm" else { return nil }
        let rest = trimmed[schemeEnd.upperBound...]
        guard let q = rest.firstIndex(of: "?"), rest[..<q] == "pair" else { return nil }
        let query = parseQuery(String(rest[rest.index(after: q)...]))
        guard query["v"] == "1" else { return nil }
        // only addresses of a home network: a code cannot send the phone into the internet
        var addresses: [String] = []
        for a in (query["a"] ?? "").split(separator: ",", omittingEmptySubsequences: false) {
            let s = a.trimmingCharacters(in: .whitespaces)
            if isPrivateIPv4(s) && !addresses.contains(s) { addresses.append(s) }
        }
        guard !addresses.isEmpty else { return nil }
        guard let port = query["p"].flatMap({ Int($0) }), (1...65535).contains(port) else { return nil }
        guard let fingerprint = query["f"], Pin.isFingerprint(fingerprint) else { return nil }
        guard let code = query["c"], onlyChars(code, allowed: base64URL, length: 16...64) else { return nil }
        let cleaned = cleanName(query["n"] ?? "")
        let name = cleaned.isEmpty ? "PC" : cleaned
        let relayURL = query["r"].flatMap { Relay.isValidURL($0) ? $0 : nil }
        let relayID = relayURL == nil ? nil : query["i"].flatMap { Relay.isValidID($0) ? $0 : nil }
        return PairingInfo(pcName: name, addresses: Array(addresses.prefix(8)), port: port, fingerprint: fingerprint,
                           code: code, relayURL: relayID == nil ? nil : relayURL, relayID: relayID)
    }

    /// 10/8, 172.16/12, 192.168/16 written as four numbers
    public static func isPrivateIPv4(_ s: String) -> Bool {
        let parts = s.split(separator: ".", omittingEmptySubsequences: false)
        guard parts.count == 4 else { return false }
        var n: [Int] = []
        for p in parts {
            guard !p.isEmpty, p.count <= 3, p.allSatisfy({ $0.isASCII && $0.isNumber }), let v = Int(p), v <= 255 else {
                return false
            }
            n.append(v)
        }
        return n[0] == 10 || (n[0] == 172 && (16...31).contains(n[1])) || (n[0] == 192 && n[1] == 168)
    }

    /// The computer's name as plain text, at most 60 characters: no control characters and no direction marks. Everything
    /// else stays, also the half-space of Persian names.
    static func cleanName(_ name: String) -> String {
        let kept = name.unicodeScalars.filter { !isControl($0) && !isDirectionMark($0) }
        return String(String(String.UnicodeScalarView(kept)).trimmingCharacters(in: .whitespaces).prefix(60))
    }

    // Java's isISOControl: U+0000–U+001F and U+007F–U+009F
    private static func isControl(_ c: Unicode.Scalar) -> Bool { c.value <= 0x1F || (0x7F...0x9F).contains(c.value) }

    // Unicode's Bidi_Control
    private static func isDirectionMark(_ c: Unicode.Scalar) -> Bool {
        switch c.value {
        case 0x061C, 0x200E, 0x200F, 0x202A...0x202E, 0x2066...0x2069: true
        default: false
        }
    }

    /// `URLSearchParams` style: `+` is a space, `%XX` is decoded; a key without `=` is skipped; the last value wins.
    private static func parseQuery(_ raw: String) -> [String: String] {
        var out: [String: String] = [:]
        for part in raw.split(separator: "&") {
            guard let eq = part.firstIndex(of: "="), eq != part.startIndex else { continue }
            out[decode(part[..<eq])] = decode(part[part.index(after: eq)...])
        }
        return out
    }

    private static func decode(_ s: Substring) -> String {
        s.replacingOccurrences(of: "+", with: " ").removingPercentEncoding ?? ""
    }
}

let base64URL = Set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")

func onlyChars(_ s: String, allowed: Set<Character>, length: ClosedRange<Int>) -> Bool {
    length.contains(s.count) && s.allSatisfy { allowed.contains($0) }
}

/// Away from home (docs/phone-away.md): the StarkLLM relay passes the encrypted bytes between phone and PC.
public enum Relay {
    /// only wss:// to a public name (a pairing code cannot send the phone to a device of the home network this way)
    public static func isValidURL(_ url: String?) -> Bool {
        guard let url, url.hasPrefix("wss://"), url.count <= 200 else { return false }
        let afterScheme = url.dropFirst("wss://".count)
        let host = afterScheme.prefix { $0 != "/" }.prefix { $0 != ":" }
        return host.contains(".") && !PairingInfo.isPrivateIPv4(String(host))
            && host.allSatisfy { ($0.isLetter || $0.isNumber) || $0 == "." || $0 == "-" }
    }

    /// the PC's relay id: 128 random bits or more, base64url
    public static func isValidID(_ id: String) -> Bool { onlyChars(id, allowed: base64URL, length: 22...64) }

    /// the WebSocket address of a phone for the PC with this relay id
    public static func phoneURL(relayURL: String, id: String) -> URL? {
        var base = relayURL
        while base.hasSuffix("/") { base.removeLast() }
        return URL(string: "\(base)/v1/phone?id=\(id)")
    }
}

/// The ids a PC is known by at the relay (desktop/test/fixtures/relay-id-move.json): the one it named last and, while the
/// move to it goes on, the one of before. Until the relay knows the new one, the earlier one still reaches the PC,
/// without pairing again.
public struct RelayIDs: Equatable, Sendable {
    public let current: String
    /// nil when no move is going on
    public let earlier: String?

    /// nil when `current` is no relay id
    public init?(current: String?, earlier: String? = nil) {
        guard let current, Relay.isValidID(current) else { return nil }
        self.current = current
        self.earlier = earlier.flatMap { Relay.isValidID($0) && $0 != current ? $0 : nil }
    }

    /// what the PC's hello says: the ids from then on, nil when nothing changes (none, no relay id, or one known here).
    /// Named again during a move, the id of before the move stays the earlier one: the PC still takes this device there.
    public func learning(_ id: String?) -> RelayIDs? {
        guard let id, Relay.isValidID(id), id != current, id != earlier else { return nil }
        return RelayIDs(current: id, earlier: earlier ?? current)
    }

    /// the PC takes this device on its own id: the move is over
    public var moved: RelayIDs { RelayIDs(current: current)! }
}
