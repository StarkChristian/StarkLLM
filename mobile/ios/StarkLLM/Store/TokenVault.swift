import Foundation
import Security

/// Where the device tokens live: the phone's key to each paired PC. The app keeps them in the Keychain, readable only
/// while the device is unlocked and never in a backup or iCloud Keychain (docs/ios-companion-plan.md, 3.2).
protocol TokenVault: Sendable {
    func token(for pcID: String) -> String?
    func setToken(_ token: String, for pcID: String) throws
    func removeToken(for pcID: String)
}

struct KeychainVault: TokenVault {
    var service = "com.starkllm.app.device-token"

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
        let status = SecItemAdd(q as CFDictionary, nil)
        guard status == errSecSuccess else { throw VaultError(status: status) }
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
