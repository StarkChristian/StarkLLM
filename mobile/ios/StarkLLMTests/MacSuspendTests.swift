import Foundation
import Testing
@testable import StarkLLM

/// The mark that lets macOS pause the app while Metal's cache file is locked (MacSuspend.swift)
struct MacSuspendTests {
    /// the bytes of the mark on a file; nil without one
    private func mark(on url: URL) -> [UInt8]? {
        var bytes = [UInt8](repeating: 0, count: 8)
        let n = getxattr(url.path, MacSuspend.mark, &bytes, bytes.count, 0, 0)
        return n < 0 ? nil : Array(bytes.prefix(n))
    }

    @Test func onlyTheOpenLockFileOfMetalIsMarked() throws {
        let root = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: root) }
        let db = root.appending(path: "com.apple.metal/archiveUsage.db")
        try FileManager.default.createDirectory(at: db, withIntermediateDirectories: true)
        let lock = db.appending(path: "lock.mdb"), data = db.appending(path: "data.mdb")
        for file in [lock, data] { try Data([7]).write(to: file) }
        // the temporary folder is unique, so Metal's own file of the test app is not touched
        let suffix = "/\(root.lastPathComponent)\(MacSuspend.file)"

        #expect(MacSuspend.markOpenFiles(endingIn: suffix) == 0)
        #expect(mark(on: lock) == nil)

        let opened = try [lock, data].map { try FileHandle(forUpdating: $0) }
        defer { opened.forEach { try? $0.close() } }
        #expect(MacSuspend.markOpenFiles(endingIn: suffix) == 1)
        #expect(mark(on: lock) == [1])
        #expect(mark(on: data) == nil)
        #expect(try Data(contentsOf: lock) == Data([7]))
    }
}
