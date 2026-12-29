import Foundation
import Observation
import StarkCore
import StarkLink

/// What pairing needs from the PC; the app uses the phone link, the tests a stand-in.
protocol PairingService: Sendable {
    func pair(_ info: PairingInfo, deviceName: String, nonce: String, earlier: PairedPC?, earlierToken: String?) async throws -> PairResponse
    func hello(_ pc: PairedPC, token: String) async throws -> Hello
}

struct LivePairingService: PairingService {
    func pair(_ info: PairingInfo, deviceName: String, nonce: String, earlier: PairedPC?, earlierToken: String?) async throws -> PairResponse {
        // pairing happens at home only: the relay is not used for it (the PC refuses it there anyway)
        let link = try PhoneLink(addresses: info.addresses, port: info.port, fingerprint: info.fingerprint, token: nil)
        return try await link.pair(code: info.code, deviceName: deviceName, replaces: earlier?.deviceID,
                                   replacesToken: earlierToken, nonce: nonce)
    }

    func hello(_ pc: PairedPC, token: String) async throws -> Hello {
        let link = try PhoneLink(addresses: pc.addresses, port: pc.port, fingerprint: pc.fingerprint, token: token,
                                 relayURL: pc.relayURL, relayID: pc.relayID)
        return try await link.hello()
    }
}

/// Pairing with a PC from its QR code (the Android app's pairing flow): read the code, ask the user to confirm the PC's
/// name and address, pair, keep the token in the Keychain, say hello.
@MainActor @Observable
final class PairingModel {
    enum State: Equatable {
        case idle
        /// a StarkLLM code was read: the user confirms the PC before anything is sent
        case confirm(PairingInfo)
        /// the PC shows this device's name and `match`, and the person there allows it or not
        case pairing(PairingInfo, match: String)
        case paired(pcName: String, version: String)
        case failed(String)
    }

    private(set) var state: State = .idle
    @ObservationIgnored private var asking: Task<PairResponse, Error>?
    private let store: LinkStore
    private let service: PairingService
    private let deviceName: String

    init(store: LinkStore, service: PairingService = LivePairingService(), deviceName: String) {
        self.store = store
        self.service = service
        self.deviceName = deviceName
    }

    /// the PC is being asked: the screen stays until it answered, or a pairing it made would be lost
    var isPairing: Bool { if case .pairing = state { true } else { false } }
    var isPaired: Bool { if case .paired = state { true } else { false } }

    /// a text the camera or a picture gave: any QR code may be seen, only a StarkLLM pairing code is taken
    func scanned(_ text: String) {
        guard case .idle = state else { return }
        guard let info = PairingInfo.parse(text) else {
            state = .failed(String(localized: "not_a_starkllm_code"))
            return
        }
        state = .confirm(info)
    }

    /// While the PC is asked, the request ends first: `confirm()` goes back to the scanner, or keeps a pairing that the PC
    /// made just before.
    func cancel() {
        if let asking { asking.cancel() } else { state = .idle }
    }

    func confirm() async {
        guard case .confirm(let info) = state else { return }
        let nonce = PairMatch.nonce()
        state = .pairing(info, match: PairMatch.code(pairingCode: info.code, fingerprint: info.fingerprint, nonce: nonce))
        // the answer waits for a person at the PC: this device may be left for a moment meanwhile
        let background = BackgroundTime("pairing")
        defer { background.end() }
        // the same PC paired before: the PC replaces that pairing instead of listing this device twice
        let earlier = store.all.first { $0.pins.accepts(info.fingerprint) }
        let token = earlier.flatMap(store.token(for:))
        let ask = Task { [service, deviceName] in
            try await service.pair(info, deviceName: deviceName, nonce: nonce, earlier: earlier, earlierToken: token)
        }
        asking = ask
        do {
            defer { asking = nil }
            let answer = try await ask.value
            let pc = PairedPC(pcName: answer.pcName.isEmpty ? info.pcName : answer.pcName, addresses: info.addresses,
                              port: info.port, fingerprint: info.fingerprint, deviceID: answer.deviceID,
                              relayURL: info.relayURL, relayID: info.relayID,
                              // everything stays under the id it has, also with another certificate
                              linkID: earlier.flatMap { $0.id == info.fingerprint ? nil : $0.id })
            try store.save(pc, token: answer.token)
            let hello = try? await service.hello(pc, token: answer.token)
            state = .paired(pcName: pc.pcName, version: hello?.version ?? answer.version)
        } catch where ask.isCancelled {
            state = .idle
        } catch let error as APIError {
            state = .failed(Self.text(for: error.problem))
        } catch {
            state = .failed(Self.text(for: .server))
        }
    }

    /// what the screens say about a problem
    static func text(for problem: Problem) -> String { problem.text }
}
