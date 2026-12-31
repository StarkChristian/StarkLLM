import CryptoKit
import Foundation
import Security

/// A question asked while the PC could not be reached. It waits on this device, encrypted, and goes to the same PC when
/// it answers again; the user can cancel it. It is never sent anywhere else.
struct QueuedQuestion: Codable, Equatable, Identifiable, Sendable {
    var id = UUID().uuidString
    /// the PC it was asked of: it is sent only there
    var pcID: String
    var workspaceID: Int
    var workspaceName = ""
    /// the chat it was asked in; nil: a new chat
    var chatID: Int?
    /// the new chat of this app it was asked in: the questions of one new chat become one chat on the PC. Optional: a
    /// question that an earlier version stored has none.
    var newChat: String?
    var text: String
    var model: String?
    var useKnowledgeBase = false
    /// Optional: a question that an earlier version stored has none
    var useWebSearch: Bool?
    /// the documents attached in its chat before it was asked. Optional for the same reason.
    var freshDocumentIDs: [Int]?
    var language: String?
    var askedAt = Date()
    /// the PC refused it (the workspace is gone, the phone may no longer ask), or it is not known whether the PC got it:
    /// not tried again
    var failed = false
    /// failed because it went out, or the app ended while it was being sent: the PC may have it already. Optional: a
    /// question that an earlier version stored has none.
    var interrupted: Bool?
    /// set while it is being sent. Found set at the start of the app: the app ended meanwhile, so the PC may have it.
    var sending = false
}

/// The waiting questions, oldest first (the Android app's QuestionQueue.kt): sealed with AES-256-GCM in a file that is
/// protected while the device is locked and not in backups; the key is in the Keychain of this device only.
final class QuestionQueue: @unchecked Sendable {
    static let max = 20

    private let file: URL
    private let keys: QueueKeyStore
    private let lock = NSLock()

    init(directory: URL, keys: QueueKeyStore) {
        file = directory.appendingPathComponent("waiting-questions.sealed")
        self.keys = keys
        // what was being sent when the app ended may have arrived: it is never sent a second time
        lock.withLock { change { $0.sending ? $0.mutated { $0.sending = false; $0.failed = true; $0.interrupted = true } : $0 } }
    }

    static func live() -> QuestionQueue {
        QuestionQueue(directory: FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0],
                      keys: KeychainQueueKey())
    }

    func forPC(_ id: String) -> [QueuedQuestion] { lock.withLock { (try? read()) ?? [] }.filter { $0.pcID == id } }

    /// false: the queue is full, or it cannot be written now (the device is locked)
    func add(_ q: QueuedQuestion) -> Bool {
        lock.withLock {
            guard let now = try? read(), now.count < Self.max else { return false }
            return (try? write(now + [q])) != nil
        }
    }

    /// nothing more is kept; false while it cannot be read
    var isFull: Bool { lock.withLock { ((try? read()) ?? []).count >= Self.max } }

    func remove(_ id: String) { lock.withLock { change { $0.id == id ? nil : $0 } } }

    func markFailed(_ id: String, interrupted: Bool = false) {
        lock.withLock { change { $0.id == id ? $0.mutated { $0.failed = true; $0.sending = false; $0.interrupted = interrupted } : $0 } }
    }

    /// "Send again" on a failed question, by the user's hand only: it waits again, once
    func sendAgain(_ id: String) {
        lock.withLock { change { $0.id == id && $0.failed ? $0.mutated { $0.failed = false; $0.sending = false; $0.interrupted = nil } : $0 } }
    }

    /// false: it could not be written down, so the question must not be sent now
    func setSending(_ id: String, _ sending: Bool) -> Bool {
        lock.withLock { change { $0.id == id ? $0.mutated { $0.sending = sending } : $0 } }
    }

    /// The PC made a chat of this new chat: its other questions go into that chat too
    func join(_ newChat: String, to chatID: Int) {
        lock.withLock { change { $0.newChat == newChat && $0.chatID == nil ? $0.mutated { $0.chatID = chatID } : $0 } }
    }

    /// the PC was unpaired: its questions are dropped
    func removePC(_ id: String) { lock.withLock { change { $0.pcID == id ? nil : $0 } } }

    /// the last PC was unpaired: the key goes too
    func destroy() {
        lock.withLock {
            try? FileManager.default.removeItem(at: file)
            keys.destroy()
        }
    }

    /// the device was locked when the app started: what was being sent is looked at again
    func recoverInterrupted(except current: String?) {
        lock.withLock {
            guard let all = try? read(), all.contains(where: { $0.sending && $0.id != current }) else { return }
            change { $0.sending && $0.id != current ? $0.mutated { $0.sending = false; $0.failed = true; $0.interrupted = true } : $0 }
        }
    }

    @discardableResult
    private func change(_ each: (QueuedQuestion) -> QueuedQuestion?) -> Bool {
        guard let before = try? read() else { return false }
        let after = before.compactMap(each)
        if after == before { return true }
        return (try? write(after)) != nil
    }

    /// Throws while the file or the key cannot be read (a locked device): that must not look like an empty queue, or the
    /// next question would replace the waiting ones. A key that is gone for good means nothing can be read any more.
    private func read() throws -> [QueuedQuestion] {
        guard FileManager.default.fileExists(atPath: file.path) else { return [] }
        let data = try Data(contentsOf: file)
        guard let key = try keys.key() else { return [] }
        guard let box = try? AES.GCM.SealedBox(combined: data), let plain = try? AES.GCM.open(box, using: key) else { return [] }
        return (try? JSONDecoder().decode([QueuedQuestion].self, from: plain)) ?? []
    }

    private func write(_ items: [QueuedQuestion]) throws {
        if items.isEmpty {
            if FileManager.default.fileExists(atPath: file.path) { try FileManager.default.removeItem(at: file) }
            return
        }
        let key = try keys.key() ?? keys.create()
        guard let sealed = try AES.GCM.seal(try JSONEncoder().encode(items), using: key).combined else { throw VaultError(status: errSecParam) }
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(), withIntermediateDirectories: true)
        try sealed.write(to: file, options: [.atomic, .completeFileProtection])
        var url = file
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try url.setResourceValues(values)
    }
}

private extension QueuedQuestion {
    func mutated(_ change: (inout QueuedQuestion) -> Void) -> QueuedQuestion {
        var q = self
        change(&q)
        return q
    }
}

/// The key of the queue
protocol QueueKeyStore: Sendable {
    /// nil: there is none; throws when it cannot be read now (the device is locked)
    func key() throws -> SymmetricKey?
    func create() throws -> SymmetricKey
    func destroy()
}

struct KeychainQueueKey: QueueKeyStore {
    var service = "com.starkllm.app.queue-key"

    private var query: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service, kSecAttrAccount as String: "queue"]
    }

    func key() throws -> SymmetricKey? {
        var q = query
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: CFTypeRef?
        let status = SecItemCopyMatching(q as CFDictionary, &out)
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess, let data = out as? Data, data.count == 32 else { throw VaultError(status: status) }
        return SymmetricKey(data: data)
    }

    func create() throws -> SymmetricKey {
        let key = SymmetricKey(size: .bits256)
        var q = query
        q[kSecValueData as String] = key.withUnsafeBytes { Data($0) }
        q[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        let status = SecItemAdd(q as CFDictionary, nil)
        guard status == errSecSuccess else { throw VaultError(status: status) }
        return key
    }

    func destroy() { SecItemDelete(query as CFDictionary) }
}

/// For tests and the demo: the key in memory; `locked` stands for a locked device
final class MemoryQueueKey: QueueKeyStore, @unchecked Sendable {
    private let lock = NSLock()
    private var stored: SymmetricKey?
    private var _locked = false

    var locked: Bool {
        get { lock.withLock { _locked } }
        set { lock.withLock { _locked = newValue } }
    }

    func key() throws -> SymmetricKey? {
        try lock.withLock {
            if _locked { throw VaultError(status: errSecInteractionNotAllowed) }
            return stored
        }
    }

    func create() throws -> SymmetricKey {
        let key = SymmetricKey(size: .bits256)
        lock.withLock { stored = key }
        return key
    }

    func destroy() { lock.withLock { stored = nil } }
}
