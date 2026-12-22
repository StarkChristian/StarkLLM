import CryptoKit
import Foundation
import Security
import StarkCore

/// What a PC last said, to show when the app starts and the PC cannot be reached (#668; the Android app keeps the same)
struct KeptPC: Codable, Equatable, Sendable {
    var workspaces: [Workspace]?
    var deadlines: [Deadline]?
}

/// The workspaces and deadlines of the paired PCs, one sealed file per PC. Deadlines quote letters, so they are stored
/// like the waiting questions (QuestionQueue): AES-256-GCM, protected while the device is locked, not in backups, with
/// the key in the Keychain of this device only.
final class KeptData: @unchecked Sendable {
    private let directory: URL
    private let keys: QueueKeyStore
    private let lock = NSLock()

    init(directory: URL, keys: QueueKeyStore) {
        self.directory = directory.appendingPathComponent("kept", isDirectory: true)
        self.keys = keys
    }

    static func live() -> KeptData {
        KeptData(directory: FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0],
                 keys: KeychainQueueKey(service: "com.starkllm.app.kept-key"))
    }

    /// nil: nothing is kept, or it cannot be read now (the device is locked)
    func read(_ pcID: String) -> KeptPC? { lock.withLock { open(pcID) } }

    /// changes what is kept; a failure only means that the next start without the PC shows less
    func update(_ pcID: String, _ change: (inout KeptPC) -> Void) {
        lock.withLock {
            let before = open(pcID)
            var kept = before ?? KeptPC()
            change(&kept)
            if kept != before { try? write(kept, to: file(pcID)) }
        }
    }

    /// the PC was unpaired
    func remove(_ pcID: String) { lock.withLock { try? FileManager.default.removeItem(at: file(pcID)) } }

    /// the last PC was unpaired: the key goes too
    func destroy() {
        lock.withLock {
            try? FileManager.default.removeItem(at: directory)
            keys.destroy()
        }
    }

    /// the PC's id is not written into a file name as it is
    private func file(_ pcID: String) -> URL {
        let name = SHA256.hash(data: Data(pcID.utf8)).map { String(format: "%02x", $0) }.joined()
        return directory.appendingPathComponent(name + ".sealed")
    }

    private func open(_ pcID: String) -> KeptPC? {
        guard let data = try? Data(contentsOf: file(pcID)), let key = try? keys.key(),
              let box = try? AES.GCM.SealedBox(combined: data), let plain = try? AES.GCM.open(box, using: key) else { return nil }
        return try? JSONDecoder().decode(KeptPC.self, from: plain)
    }

    private func write(_ kept: KeptPC, to file: URL) throws {
        let key = try keys.key() ?? keys.create()
        guard let sealed = try AES.GCM.seal(try JSONEncoder().encode(kept), using: key).combined else { throw VaultError(status: errSecParam) }
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        try sealed.write(to: file, options: [.atomic, .completeFileProtection])
        var url = file
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        try url.setResourceValues(values)
    }
}

/// not in DemoChat.swift: the share extension has the demo too, but keeps nothing
extension DemoChatService {
    static var kept: KeptData? {
        guard coldStart else { return nil }
        let kept = KeptData(directory: FileManager.default.temporaryDirectory.appendingPathComponent("demo-kept"), keys: MemoryQueueKey())
        let demo = DemoChatService()
        kept.update(pc.id) {
            $0.workspaces = demo.sampleWorkspaces
            $0.deadlines = try? demo.sampleDeadlines().deadlines
        }
        return kept
    }
}
