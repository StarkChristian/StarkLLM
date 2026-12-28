import Foundation

/// Why a request failed, in words the screens can show. `removesPairing`: the phone forgets the PC. Only the paired PC
/// itself can say that, over the pinned connection with the phone's token ("not-paired"); a device with another
/// certificate (`wrongPC`) cannot, or anyone in the Wi-Fi could unpair the phone. (Android: `Problem` in `StarkApi.kt`)
public enum Problem: String, Error, Sendable {
    case unreachable, wrongPC, codeClosed, wrongCode, tooManyDevices, unpaired, pcOffline, notSignedIn, notAllowed
    case awayOff, pairAtHome, unreachableAway, server
    /// the person at the PC did not allow this device, did not answer in time, or is being asked about another one
    case pairingRefused, pairingTimeout, pairingBusy
    /// StarkLLM on the PC is locked (Windows Hello / Touch ID): it answers again once it is unlocked there
    case pcLocked
    /// the PC took the request and then said nothing for too long: it is there, and busy
    case noAnswer
    /// the PC is there and refused for now: its engine is still starting
    case notReady
    /// the PC is there and takes nothing from this device for 10 minutes: too many wrong codes or passwords came from it
    case tooManyTries

    public var removesPairing: Bool { self == .unpaired }

    /// the PC answered and refuses everything for now; it passes by itself
    public var refusesForNow: Bool { self == .notReady || self == .tooManyTries }

    /// The problem of an answer that is not a success: the PC's `{"error": "<code>"}`, else the HTTP status.
    public static func of(status: Int, body: Data) -> Problem {
        let code = (try? JSONDecoder().decode(ErrorBody.self, from: body))?.error
        switch code {
        case "not-paired": return .unpaired
        case "offline": return .pcOffline
        case "pairing-closed": return .codeClosed
        case "wrong-code": return .wrongCode
        case "pairing-refused": return .pairingRefused
        case "pairing-timeout": return .pairingTimeout
        case "pairing-busy": return .pairingBusy
        case "too-many-devices": return .tooManyDevices
        case "not-allowed": return .notAllowed
        case "away-off": return .awayOff
        case "pair-at-home": return .pairAtHome
        case "pc-locked": return .pcLocked
        case "engine-not-ready": return .notReady
        case "try-later": return .tooManyTries
        default: return status == 401 ? .notSignedIn : .server
        }
    }

    /// the code next to the text of a refused upload: `{"detail": text, "reason": code}`
    public static func reason(in body: Data) -> String? { (try? JSONDecoder().decode(ReasonBody.self, from: body))?.reason }

    /// A 403 that says this way is not open for this phone (relay or direct way), so the next way is tried.
    public static func refusesWay(status: Int, body: Data) -> Bool {
        guard status == 403 else { return false }
        let text = String(decoding: body.prefix(512), as: UTF8.self)
        return text.contains("away-off") || text.contains("direct-off") || text.contains("wrong-device")
    }

    private struct ReasonBody: Decodable {
        let reason: String?
    }

    private struct ErrorBody: Decodable {
        let error: String?
    }
}

/// A failed request: the problem and what the PC or the connection said (never a token).
public struct APIError: Error, Sendable, CustomStringConvertible {
    public let problem: Problem
    public let detail: String
    /// the whole request went out before the connection broke: the PC may have it, so it must not be sent again
    public let sent: Bool
    /// why the PC refused an upload, as a code (2.10)
    public let reason: String?

    public init(_ problem: Problem, _ detail: String = "", sent: Bool = false, reason: String? = nil) {
        self.problem = problem
        self.detail = detail
        self.sent = sent
        self.reason = reason
    }

    /// the PC could not be reached at all (not: it refused, or another device answered at its address): a question may
    /// wait and be sent later
    public var keepsForLater: Bool { !sent && [.unreachable, .unreachableAway, .pcOffline].contains(problem) }

    /// a waiting question goes on waiting: the PC does not have it, and this passes (its engine is starting, nobody is
    /// signed in there, this device is in another Wi-Fi where something else has the PC's address)
    public var staysWaiting: Bool {
        keepsForLater || (!sent && [.notReady, .tooManyTries, .notSignedIn, .wrongPC, .awayOff, .pcLocked].contains(problem))
    }

    public var description: String { "\(problem.rawValue) \(detail)" }
}
