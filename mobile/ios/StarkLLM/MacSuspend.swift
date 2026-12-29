import Foundation
import UIKit

/// The iPhone app on a Mac: without this, macOS ends it with 0xdead10cc ("quit unexpectedly") each time it pauses it, about
/// half a minute after its window is hidden and another app is in front.
///
/// macOS ends an app that holds a file lock while it is paused, unless the file carries the mark below. Metal keeps five
/// cache files locked for as long as the app runs. It marks four of them itself and forgets archiveUsage.db/lock.mdb
/// (macOS 27.2, 24 December 2026; nothing of ours is locked). So the app sets the same mark on that one file. Its content is
/// one byte 01: an empty mark does not count. The mark's name is not documented by Apple. If it stops working, the app is
/// ended as before; nothing else depends on it. iPhone and iPad are left alone.
enum MacSuspend {
    static let mark = "com.apple.runningboard.can-suspend-locked"
    static let file = "/com.apple.metal/archiveUsage.db/lock.mdb"

    /// Marks the file each time the app goes to the background: Metal makes it only after the first frame.
    @MainActor
    static func start() {
        guard ProcessInfo.processInfo.isiOSAppOnMac else { return }
        NotificationCenter.default.addObserver(
            forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: nil
        ) { _ in markOpenFiles() }
    }

    /// Sets the mark on the open file that ends in `suffix`, and on no other. How many were marked.
    @discardableResult
    static func markOpenFiles(endingIn suffix: String = file) -> Int {
        var marked = 0
        var path = [CChar](repeating: 0, count: Int(MAXPATHLEN))
        for fd in 0..<min(getdtablesize(), 4096) {
            guard fcntl(fd, F_GETPATH, &path) == 0 else { continue }
            let name = String(decoding: path.prefix { $0 != 0 }.map(UInt8.init(bitPattern:)), as: UTF8.self)
            guard name.hasSuffix(suffix) else { continue }
            var yes: UInt8 = 1
            if fsetxattr(fd, mark, &yes, 1, 0, 0) == 0 { marked += 1 }
        }
        return marked
    }
}
