import Foundation
import Network
import os
import StarkCore
import StarkLink

/// What the home and chat screens need from the PC; the app uses the phone link, the tests a stand-in.
protocol ChatService: Sendable {
    func hello() async throws -> Hello
    func workspaces() async throws -> [Workspace]
    func models() async throws -> [String]
    func chats(workspaceID: Int) async throws -> [ChatSummary]
    func session(chatID: Int) async throws -> ChatSession
    func stopAnswer(requestID: String) async throws
    func deleteChat(chatID: Int) async throws
    /// marks an answer as reported on the PC; nil takes the report back
    func reportAnswer(messageID: Int, report: AnswerReport?) async throws -> Reported
    func deadlines() async throws -> Deadlines
    /// the reminder days of the next 30 days; nil from an older PC, which does not know them
    func deadlinesAhead() async throws -> DeadlinesAhead?
    func setDeadlineDone(key: String, done: Bool) async throws
    func upload(workspaceID: Int, file: URL, fileName: String, mimeType: String,
                onProgress: @escaping @Sendable (Double) -> Void) async throws -> UploadResult
    func documentStatus(workspaceID: Int, documentID: Int) async throws -> UploadResult
    func transcribe(audio: Data, fileName: String, mimeType: String, uiLanguage: String?, phoneLanguages: String) async throws -> Transcription
    func transcribeAgain(id: String, language: String) async throws -> Transcription
    func dictationDone(id: String, kept: Bool) async throws
    func home() async throws -> Home
    func inboxCount() async throws -> Int
    func pcStatus() async throws -> PCStatus
    func engineStatus() async throws -> EngineStatus
    func action(_ name: String) async throws -> Bool
    /// sends a question; `onText` gets the whole answer so far. Returns the chat's id. Cancelling the task stops it.
    func ask(_ request: ChatRequest, onChat: @Sendable (Int) -> Void, onText: @Sendable (String) -> Void) async throws -> Int
}

extension PhoneLink: ChatService {}

extension LinkStore {
    /// the connection to a paired PC; nil when its token is gone. The app's own connection looks for a direct way away
    /// from home (docs/phone-away.md); the share extension's (`readsOnly`) does not: it lives for a few seconds only.
    func link(to pc: PairedPC, readsOnly: Bool = false, onRoute: @escaping @Sendable (Route) -> Void) -> PhoneLink? {
        guard let token = token(for: pc) else { return nil }
        // away from home last time: the next start tries the direct way or the relay before the home addresses
        let away = "StarkLastAway." + pc.id
        let keepPins: (@Sendable (String, String?) -> LinkPins?)? = readsOnly ? nil : { @Sendable [self] over, next in
            self.keepPins(for: pc.id, helloOver: over, announcing: next)
        }
        return try? PhoneLink(addresses: pc.addresses, port: pc.port, fingerprint: pc.fingerprint, nextPin: pc.nextFingerprint, token: token,
                              relayURL: pc.relayURL, relayID: pc.relayID, earlierRelayID: pc.earlierRelayID,
                              // the PC writes its dates in the user's calendar; "auto" is what it does anyway
                              moreHeaders: {
                                  let choice = CalendarChoice.current
                                  return choice == .auto ? [] : [(CalendarChoice.header, choice.rawValue)]
                              },
                              onAddressWorked: { [self] in if !readsOnly { try? preferAddress($0, for: pc.id) } },
                              keepPins: keepPins,
                              keepRelayIDs: { [self] in !readsOnly && (try? setRelayIDs($0, url: $1, for: pc.id)) != nil },
                              onRouteChanged: { route in
                                  UserDefaults.standard.set(route != .home, forKey: away)
                                  onRoute(route)
                              },
                              tryDirect: !readsOnly, startAway: UserDefaults.standard.bool(forKey: away))
    }
}

extension LinkStore {
    /// the connection at home only, without the relay (the reminders)
    func homeLink(to pc: PairedPC) -> PhoneLink? {
        guard let token = token(for: pc) else { return nil }
        return try? PhoneLink(addresses: pc.addresses, port: pc.port, fingerprint: pc.fingerprint, nextPin: pc.nextFingerprint, token: token)
    }
}

/// Wi-Fi <-> mobile data: the way to the PC is found again (home network, direct, relay; docs/phone-away.md). Leaving
/// the screen drops the direct UDP way (iOS suspends the app, the routers forget the path); coming back looks again.
final class NetworkWatch: Sendable {
    private let monitor = NWPathMonitor()
    private let link: PhoneLink
    /// the last network seen. On mobile data iOS reports the same path every few seconds; only a real change (another
    /// interface, Wi-Fi <-> mobile data, offline) drops the direct way and tries the home addresses first again.
    private let last = OSAllocatedUnfairLock<String?>(initialState: nil)

    init(_ link: PhoneLink) {
        self.link = link
        let last = last
        monitor.pathUpdateHandler = { path in
            let now = Self.key(path)
            let changed = last.withLock { old in
                defer { old = now }
                return old != nil && old != now
            }
            if changed { Task { await link.networkChanged() } }
        }
        monitor.start(queue: DispatchQueue(label: "com.starkllm.network"))
    }

    func appActive(_ active: Bool) {
        let link = link
        Task { active ? await link.cameBack() : await link.leftForeground() }
    }

    /// what makes a network another one: whether it is usable and through which interfaces
    static func key(_ path: NWPath) -> String {
        "\(path.status) " + path.availableInterfaces.map { "\($0.name)/\($0.type)" }.joined(separator: ",")
    }

    deinit { monitor.cancel() }
}
