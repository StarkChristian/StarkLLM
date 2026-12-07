import Foundation
import Security

/// Where the device tokens live: the phone's key to each paired PC. The app keeps them in the Keychain, readable only
/// while the device is unlocked and never in a backup or iCloud Keychain, in a group it shares with the share extension
/// only (docs/ios-companion-plan.md, 3.2).
protocol TokenVault: Sendable {
    func token(for pcID: String) -> String?
    func setToken(_ token: String, for pcID: String) throws
    func removeToken(for pcID: String)
}

struct KeychainVault: TokenVault {
    var service = "com.starkllm.app.device-token"
    /// nil: the app's own group
    var group: String?

    private func query(_ pcID: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: service,
         kSecAttrAccount as String: pcID]
    }

    func token(for pcID: String) -> String? {
        var q = query(pcID)
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let data = out as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    func setToken(_ token: String, for pcID: String) throws {
        removeToken(for: pcID)
        var q = query(pcID)
        q[kSecValueData as String] = Data(token.utf8)
        q[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        if let group { q[kSecAttrAccessGroup as String] = group }
        let status = SecItemAdd(q as CFDictionary, nil)
        guard status == errSecSuccess else { throw VaultError(status: status) }
    }

    /// Tokens of an earlier version are in the app's own group. Each is copied into the shared one, read back, and only
    /// then removed there; after an interruption or on a locked device it is done again (reading finds a token in either
    /// group). An own item is never older: an earlier version that was installed again writes there.
    func migrate(readBack: ((String) -> Data?)? = nil) {
        guard let group else { return }
        for (account, from, data) in items() where from != group {
            let there = item(account, in: group)
            if there != data {
                guard write(data, for: account, in: group, over: there != nil),
                      (readBack?(account) ?? (readBack == nil ? item(account, in: group) : nil)) == data else { continue }
            }
            var q = query(account)
            q[kSecAttrAccessGroup as String] = from
            SecItemDelete(q as CFDictionary)
        }
    }

    /// every token the app can see: PC, access group, token
    func items() -> [(account: String, group: String, data: Data)] {
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecMatchLimit as String: kSecMatchLimitAll, kSecReturnAttributes as String: true,
                                kSecReturnData as String: true]
        var out: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let all = out as? [[String: Any]] else { return [] }
        return all.compactMap { i in
            guard let account = i[kSecAttrAccount as String] as? String, let group = i[kSecAttrAccessGroup as String] as? String,
                  let data = i[kSecValueData as String] as? Data else { return nil }
            return (account, group, data)
        }
    }

    private func item(_ account: String, in group: String) -> Data? {
        items().first { $0.account == account && $0.group == group }?.data
    }

    private func write(_ data: Data, for account: String, in group: String, over: Bool) -> Bool {
        var q = query(account)
        q[kSecAttrAccessGroup as String] = group
        if over {
            return SecItemUpdate(q as CFDictionary, [kSecValueData as String: data] as CFDictionary) == errSecSuccess
        }
        q[kSecValueData as String] = data
        q[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        return SecItemAdd(q as CFDictionary, nil) == errSecSuccess
    }

    func removeToken(for pcID: String) {
        SecItemDelete(query(pcID) as CFDictionary)
    }
}

struct VaultError: Error {
    let status: OSStatus
}

/// For tests and previews: tokens in memory only
final class MemoryVault: TokenVault, @unchecked Sendable {
    private let lock = NSLock()
    private var tokens: [String: String] = [:]

    func token(for pcID: String) -> String? { lock.withLock { tokens[pcID] } }
    func setToken(_ token: String, for pcID: String) throws { lock.withLock { tokens[pcID] = token } }
    func removeToken(for pcID: String) { lock.withLock { tokens[pcID] = nil } }
    var count: Int { lock.withLock { tokens.count } }
}
