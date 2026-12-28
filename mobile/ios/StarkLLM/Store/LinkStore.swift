import Foundation
import StarkCore

/// A paired PC. The token is the phone's key to it. The id never changes: the token, the waiting questions, the kept
/// answers and the choices of this PC are stored under it, also when the PC gets another certificate.
struct PairedPC: Codable, Equatable, Identifiable, Sendable {
    var pcName: String
    var addresses: [String]
    var port: Int
    var fingerprint: String
    var deviceID: String
    var relayURL: String?
    /// the id of the PC at the relay: from the pairing code, or the one it named in a hello since (`relayURL` too, for a
    /// pairing whose code named no relay)
    var relayID: String?
    /// the id before that one, for as long as the relay does not know the new one
    var earlierRelayID: String?
    /// The fingerprint of the certificate at the first pairing. nil: the certificate is still that one (and what an
    /// earlier version of the app stored).
    var linkID: String?

    /// the fingerprint of the certificate that the PC will change to, once it announced one
    var nextFingerprint: String?

    var id: String { linkID ?? fingerprint }

    /// the certificates that are accepted; setting them keeps the id
    var pins: LinkPins {
        get { LinkPins(pin: fingerprint, nextPin: nextFingerprint) }
        set {
            let id = self.id
            (fingerprint, nextFingerprint) = (newValue.pin, newValue.nextPin)
            linkID = id == fingerprint ? nil : id
        }
    }
}

/// Keeps the paired PCs on this device (home, office, ...), as the Android app's LinkStore.kt: the list in a file in
/// the App Group (protected while the device is locked, not in backups), every token in the vault (Keychain).
final class LinkStore: @unchecked Sendable {
    private struct Stored: Codable, Equatable {
        var pcs: [PairedPC] = []
        var current: String?
    }

    fileprivate var file: URL
    private let own: URL
    private var group: URL?
    private let vault: TokenVault
    private let lock = NSLock()

    init(directory: URL, vault: TokenVault) {
        self.own = directory
        self.file = directory.appendingPathComponent(Self.fileName)
        self.vault = vault
    }

    static let fileName = "paired-pcs.json"

    /// the app's store: shared with the share extension; what an earlier version kept is moved
    static func live() -> LinkStore {
        let own = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        let store = LinkStore(directory: own, vault: KeychainVault(group: AppGroup.keychainGroup))
        store.group = AppGroup.directory
        store.migrate()
        return store
    }

    /// the share extension's: reads only; nil without an App Group
    static func shared() -> LinkStore? {
        AppGroup.directory.map { LinkStore(directory: $0, vault: KeychainVault(group: AppGroup.keychainGroup)) }
    }

    /// at every start and when the app comes to the front (a start in the background on a locked device cannot)
    func migrate() {
        lock.withLock {
            if let group { file = Self.migrated(from: own, to: group).appendingPathComponent(Self.fileName) }
        }
        (vault as? KeychainVault)?.migrate()
    }

    /// Moves the list of PCs into the App Group: written there with the same protection, read back, and only then removed
    /// here. When that is not possible now, the old place stays in use and it is tried again. A list that is in both
    /// places (interrupted, or an earlier version was installed again and paired) is put together; the own one is newer.
    static func migrated(from own: URL, to group: URL) -> URL {
        let old = own.appendingPathComponent(fileName), new = group.appendingPathComponent(fileName)
        let files = FileManager.default
        guard files.fileExists(atPath: old.path) else { return group }
        do {
            var list = try JSONDecoder().decode(Stored.self, from: Data(contentsOf: old))
            if files.fileExists(atPath: new.path) {
                let there = try JSONDecoder().decode(Stored.self, from: Data(contentsOf: new))
                list.pcs = there.pcs.filter { pc in !list.pcs.contains { $0.id == pc.id } } + list.pcs
                list.current = list.current ?? there.current
            }
            try write(try JSONEncoder().encode(list), to: new)
            guard try JSONDecoder().decode(Stored.self, from: Data(contentsOf: new)) == list else { return own }
            try files.removeItem(at: old)
            return group
        } catch {
            return own
        }
    }

    private static func write(_ data: Data, to file: URL) throws {
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try data.write(to: file, options: [.atomic, .completeFileProtection])
        var url = file
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try url.setResourceValues(values)
    }

    /// the PCs whose token is still there (a token that is gone, e.g. after a restore to another device, drops its PC)
    var all: [PairedPC] { lock.withLock { read().pcs.filter { vault.token(for: $0.id) != nil } } }

    /// the PC in use; the first one when none was chosen
    var current: PairedPC? {
        lock.withLock {
            let s = read()
            let pcs = s.pcs.filter { vault.token(for: $0.id) != nil }
            return pcs.first { $0.id == s.current } ?? pcs.first
        }
    }

    func token(for pc: PairedPC) -> String? { vault.token(for: pc.id) }

    /// adds a PC or replaces the pairing with the same PC, and makes it the current one
    func save(_ pc: PairedPC, token: String) throws {
        try lock.withLock {
            try vault.setToken(token, for: pc.id)
            var s = read()
            s.pcs.removeAll { $0.id == pc.id }
            s.pcs.append(pc)
            s.current = pc.id
            try write(s)
        }
    }

    func select(_ id: String) throws {
        try lock.withLock {
            var s = read()
            s.current = id
            try write(s)
        }
    }

    /// the address that answered last goes first next time
    func preferAddress(_ address: String, for id: String) throws {
        try lock.withLock {
            var s = read()
            guard let i = s.pcs.firstIndex(where: { $0.id == id }), s.pcs[i].addresses.first != address,
                  s.pcs[i].addresses.contains(address) else { return }
            s.pcs[i].addresses = [address] + s.pcs[i].addresses.filter { $0 != address }
            try write(s)
        }
    }

    /// What a hello of the PC changes about its certificates (`LinkPins`), in one write: the token and all that is kept
    /// stay under the id. Returns what is stored then; nil when it could not be stored (e.g. the device is locked).
    func keepPins(for id: String, helloOver fingerprint: String, announcing next: String?) -> LinkPins? {
        lock.withLock {
            var s = read()
            guard let i = s.pcs.firstIndex(where: { $0.id == id }) else { return nil }
            let pins = s.pcs[i].pins.after(helloOver: fingerprint, announcing: next)
            if pins != s.pcs[i].pins {
                s.pcs[i].pins = pins
                guard (try? write(s)) != nil else { return nil }
            }
            return pins
        }
    }

    /// the PC named its id at the relay in a hello; `url`: the relay's address, for a pairing that has none. One that has an
    /// address keeps it, and without `url` a pairing without a relay stays without
    func setRelayIDs(_ ids: RelayIDs, url: String? = nil, for id: String) throws {
        try lock.withLock {
            var s = read()
            guard let i = s.pcs.firstIndex(where: { $0.id == id }), let address = s.pcs[i].relayURL ?? url,
                  s.pcs[i].relayURL != address || s.pcs[i].relayID != ids.current || s.pcs[i].earlierRelayID != ids.earlier else { return }
            (s.pcs[i].relayURL, s.pcs[i].relayID, s.pcs[i].earlierRelayID) = (address, ids.current, ids.earlier)
            try write(s)
        }
    }

    func remove(_ id: String) throws {
        try lock.withLock {
            vault.removeToken(for: id)
            var s = read()
            s.pcs.removeAll { $0.id == id }
            if s.current == id { s.current = nil }
            try write(s)
        }
    }

    private func read() -> Stored {
        guard let data = try? Data(contentsOf: file) else { return Stored() }
        return (try? JSONDecoder().decode(Stored.self, from: data)) ?? Stored()
    }

    private func write(_ s: Stored) throws {
        try Self.write(try JSONEncoder().encode(s), to: file)
    }
}

extension LinkStore {
    /// tests: the file with the list (it must not contain a token)
    var fileForTesting: URL { file }
}
