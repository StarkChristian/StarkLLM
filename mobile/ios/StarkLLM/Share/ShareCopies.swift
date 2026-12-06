import Foundation

/// The share extension's copies of shared files. One that stayed because iOS ended the extension is removed at the next
/// share, whatever its age, unless another share is open. Every open share holds a lock, which ends with its process.
/// The lock and the copies are in the extension's own folder: iOS ends a suspended process that holds a lock in an App
/// Group. The app cannot reach them there.
final class ShareCopies: @unchecked Sendable {
    private let lock: Int32

    /// nil: the lock cannot be had, and nothing is copied
    init?(_ directory: URL = UploadFile.directory) {
        let parent = directory.deletingLastPathComponent()
        try? FileManager.default.createDirectory(at: parent, withIntermediateDirectories: true)
        let fd = open(parent.appendingPathComponent(directory.lastPathComponent + ".lock").path, O_RDWR | O_CREAT | O_CLOEXEC, 0o600)
        guard fd >= 0 else { return nil }
        // alone: whatever is there was left over
        if flock(fd, LOCK_EX | LOCK_NB) == 0 { try? FileManager.default.removeItem(at: directory) }
        // another share that starts meanwhile clears only before this one has made its copy
        guard flock(fd, LOCK_SH) == 0 else {
            close(fd)
            return nil
        }
        lock = fd
    }

    deinit { close(lock) }
}
