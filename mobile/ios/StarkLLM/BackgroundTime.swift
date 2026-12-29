import UIKit

/// The time iOS gives the app after it is left (about 30 s), for one piece of work. When it runs out, it must be given
/// back at once: an app that keeps it is not paused but ended by the system, and the open chat is gone.
@MainActor
final class BackgroundTime {
    typealias Begin = (_ name: String, _ over: @escaping @MainActor @Sendable () -> Void) -> UIBackgroundTaskIdentifier
    typealias End = (UIBackgroundTaskIdentifier) -> Void

    private var id = UIBackgroundTaskIdentifier.invalid
    private let giveBack: End

    init(_ name: String,
         begin: Begin = { UIApplication.shared.beginBackgroundTask(withName: $0, expirationHandler: $1) },
         end: @escaping End = { UIApplication.shared.endBackgroundTask($0) }) {
        giveBack = end
        id = begin(name) { [weak self] in self?.end() }
    }

    /// the work is done, or the time is over; a second call does nothing
    func end() {
        guard id != .invalid else { return }
        let id = id
        self.id = .invalid
        giveBack(id)
    }
}
