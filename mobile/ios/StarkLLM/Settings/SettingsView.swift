import SwiftUI

/// Settings: the app lock, the reminders and what the app is
struct SettingsView: View {
    let lock: AppLock
    @Bindable var reminders: Reminders
    @Environment(\.openURL) private var openURL

    var body: some View {
        let available = lock.available
        Form {
            Section {
                Toggle(isOn: Binding(get: { lock.isOn }, set: { on in Task { await lock.set(on) } })) {
                    Label("app_lock", systemImage: "lock")
                }
                .disabled(!available || lock.asking)
            } footer: {
                Text(available ? "app_lock_hint_ios" : "app_lock_unavailable_ios")
            }
            Section {
                Toggle(isOn: Binding(get: { reminders.isOn }, set: { on in Task { await reminders.set(on) } })) {
                    Label("reminders", systemImage: "bell")
                }
            } footer: {
                Text("reminders_hint_ios")
            }
            Section("about") {
                HStack(spacing: 12) {
                    Brand.logo.resizable().scaledToFit().frame(width: 36, height: 36).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(verbatim: "StarkLLM \(Self.version)").font(.headline)
                        Text("about_open_source").font(.footnote).foregroundStyle(.secondary)
                    }
                }
                .accessibilityElement(children: .combine)
            }
        }
        .navigationTitle(Text("nav_settings"))
        .alert("permission_title", isPresented: $reminders.denied) {
            Button("open_settings") { if let url = URL(string: UIApplication.openNotificationSettingsURLString) { openURL(url) } }
            Button("cancel", role: .cancel) {}
        } message: {
            Text("permission_notifications_ios")
        }
    }

    static var version: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "" }
}
