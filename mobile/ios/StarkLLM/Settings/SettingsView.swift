import SwiftUI

/// Settings: the app lock and what the app is (reminders and the look come with their own work)
struct SettingsView: View {
    let lock: AppLock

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
    }

    static var version: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "" }
}
