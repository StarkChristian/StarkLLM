import SwiftUI
import UserNotifications

@main
struct StarkLLMApp: App {
    private let store: LinkStore
    @State private var reminders: Reminders

    init() {
        UploadFile.clear()
        let store = LinkStore.live()
        self.store = store
        _reminders = State(initialValue: .live(store: store))
        SystemNotifier.register()
        UNUserNotificationCenter.current().delegate = ReminderTaps.shared
    }

    var body: some Scene {
        WindowGroup {
            RootView(store: store, reminders: reminders)
                .tint(Brand.violet)
        }
        .backgroundTask(.appRefresh(Reminders.taskID)) { await reminders.run() }
    }
}
