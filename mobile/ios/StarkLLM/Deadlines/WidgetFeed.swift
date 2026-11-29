import Foundation
import StarkCore
import WidgetKit

/// Keeps the widget's data as the app knows it: the deadlines last read from the PC in use, and the app lock
@MainActor
final class WidgetFeed {
    private let file: WidgetFile
    private let reload: () -> Void

    init(file: WidgetFile = .shared, reload: @escaping () -> Void = { WidgetCenter.shared.reloadTimelines(ofKind: WidgetData.kind) }) {
        self.file = file
        self.reload = reload
    }

    /// the deadlines were read, or one was marked as done
    func update(_ deadlines: [Deadline], locked: Bool) { save(WidgetData(deadlines, locked: locked)) }

    /// The app lock was switched. On: what the widget shows goes at once, also when the PC cannot be reached. Off: the
    /// deadlines come back with the next `update`.
    func lock() {
        guard let now = file.read() else { return }
        save(WidgetData(count: now.count, items: nil))
    }

    /// the PC was unpaired or another one is used
    func clear() { save(nil) }

    private func save(_ data: WidgetData?) { if file.write(data) { reload() } }
}
