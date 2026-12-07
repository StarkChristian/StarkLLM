import EventKit
import EventKitUI
import StarkCore
import SwiftUI

/// "Add to calendar": the system's event editor with the deadline filled in as an all-day event, and the user saves it
/// there (or not). It runs outside the app, so StarkLLM needs no calendar permission and reads no calendar.
struct CalendarEditor: UIViewControllerRepresentable {
    let deadline: Deadline
    let done: () -> Void

    /// nil: the PC sent no readable date
    static func event(for d: Deadline, in store: EKEventStore) -> EKEvent? {
        guard let day = d.day, let date = Calendar(identifier: .gregorian).date(from: day) else { return nil }
        let event = EKEvent(eventStore: store)
        event.title = d.eventTitle
        event.notes = d.eventNotes
        event.isAllDay = true
        event.startDate = date
        event.endDate = date
        event.availability = .free
        return event
    }

    func makeUIViewController(context: Context) -> EKEventEditViewController {
        let editor = EKEventEditViewController()
        let store = EKEventStore()
        editor.eventStore = store
        editor.event = Self.event(for: deadline, in: store)
        editor.editViewDelegate = context.coordinator
        return editor
    }

    func updateUIViewController(_ controller: EKEventEditViewController, context: Context) {}

    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    final class Coordinator: NSObject, @preconcurrency EKEventEditViewDelegate {
        let done: () -> Void
        init(done: @escaping () -> Void) { self.done = done }

        @MainActor func eventEditViewController(_ controller: EKEventEditViewController, didCompleteWith action: EKEventEditViewAction) {
            done()
        }
    }
}
