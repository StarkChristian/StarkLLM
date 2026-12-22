import Foundation

/// A passage shared from another app, for a question about it. iOS does not let the share sheet open the app, so the text
/// waits in the App Group until StarkLLM is opened; a new chat then has it in its field. Nothing is sent. Only the newest
/// one is kept, unreadable while the device is locked, and not in backups.
struct SharedText {
    /// as on Android (SharedFiles.MAX_TEXT)
    static let max = 20_000

    let directory: URL?
    init(_ directory: URL? = AppGroup.directory) { self.directory = directory }

    private var file: URL? { directory?.appendingPathComponent("shared-text.txt") }

    /// false: it could not be kept
    func keep(_ text: String) -> Bool {
        guard var file else { return false }
        do {
            try Data(text.prefix(Self.max).utf8).write(to: file, options: [.atomic, .completeFileProtection])
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            try file.setResourceValues(values)
            return true
        } catch {
            return false
        }
    }

    /// the text, once
    func take() -> String? {
        guard let file, let data = try? Data(contentsOf: file) else { return nil }
        remove()
        let text = String(decoding: data, as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
        return text.isEmpty ? nil : text
    }

    func remove() { if let file { try? FileManager.default.removeItem(at: file) } }
}
