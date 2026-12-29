import SwiftUI
import UserNotifications

@main
struct StarkLLMApp: App {
    private let store: LinkStore
    @State private var reminders: Reminders
    /// the theme (Doodle Night unless another is chosen)
    @AppStorage(AppTheme.key) private var themeID = AppTheme.defaultID

    init() {
        UploadFile.clear()
        let store = LinkStore.live()
        self.store = store
        _reminders = State(initialValue: .live(store: store))
        SystemNotifier.register()
        UNUserNotificationCenter.current().delegate = ReminderTaps.shared
        MacSuspend.start()
    }

    var body: some Scene {
        WindowGroup {
            RootView(store: store, reminders: reminders)
                .themed(AppTheme.named(themeID))
                // the text size and the font of Settings > Text
                .textLook()
                #if DEBUG
                .task { await reminders.rehearse() }
                #endif
        }
        .backgroundTask(.appRefresh(Reminders.taskID)) { await reminders.run() }
    }
}
