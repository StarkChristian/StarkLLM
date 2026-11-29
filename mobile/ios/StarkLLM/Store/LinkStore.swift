import Foundation

/// A paired PC. The token is the phone's key to it; the id is the PC's certificate fingerprint.
struct PairedPC: Codable, Equatable, Identifiable, Sendable {
    var pcName: String
    var addresses: [String]
    var port: Int
    var fingerprint: String
    var deviceID: String
    var relayURL: String?
    var relayID: String?

    var id: String { fingerprint }
}

/// Keeps the paired PCs on this device (home, office, ...), as the Android app's LinkStore.kt: the list in a file in
/// Application Support (protected while the device is locked, not in backups), every token in the vault (Keychain).
final class LinkStore: @unchecked Sendable {
    private struct Stored: Codable {
        var pcs: [PairedPC] = []
        var current: String?
    }

    fileprivate let file: URL
    private let vault: TokenVault
    private let lock = NSLock()

    init(directory: URL, vault: TokenVault) {
        self.file = directory.appendingPathComponent("paired-pcs.json")
        self.vault = vault
    }

    /// the app's own store
    static func live() -> LinkStore {
        let dir = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
        return LinkStore(directory: dir, vault: KeychainVault())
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
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try JSONEncoder().encode(s).write(to: file, options: [.atomic, .completeFileProtection])
        var url = file
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try url.setResourceValues(values)
    }
}

extension LinkStore {
    /// tests: the file with the list (it must not contain a token)
    var fileForTesting: URL { file }
}
