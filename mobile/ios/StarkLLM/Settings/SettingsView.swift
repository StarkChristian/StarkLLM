import SwiftUI

/// Settings: the app lock, the reminders and what the app is
struct SettingsView: View {
    let lock: AppLock
    @Bindable var reminders: Reminders
    @Environment(\.openURL) private var openURL
    @AppStorage(CalendarChoice.key) private var calendar = CalendarChoice.auto.rawValue
    /// the widget shows dates too
    var onCalendar: () -> Void = {}

    var body: some View {
        let available = lock.available
        Form {
            Section {
                Toggle(isOn: Binding(get: { lock.isOn }, set: { on in Task { await lock.set(on) } })) {
                    Label("app_lock", systemImage: "lock").labelStyle(RowLabelStyle())
                }
                .disabled(!available || lock.asking)
            } footer: {
                QuietText(available ? "app_lock_hint_ios" : "app_lock_unavailable_ios")
            }
            Section {
                Toggle(isOn: Binding(get: { reminders.isOn }, set: { on in Task { await reminders.set(on) } })) {
                    Label("reminders", systemImage: "bell").labelStyle(RowLabelStyle())
                }
            } footer: {
                QuietText("reminders_hint_ios")
            }
            Section {
                Picker(selection: $calendar) {
                    ForEach(CalendarChoice.allCases) { choice in
                        VStack(alignment: .leading) {
                            Text(Self.name(of: choice)).foregroundStyle(Color.primary)
                            let today = Dates.show(Date(), calendar: choice)
                            Text(verbatim: today).lineLimit(Dates.breaks(today) ? nil : 1).minimumScaleFactor(0.6).font(.footnote).foregroundStyle(Brand.quiet)
                        }
                        .tag(choice.rawValue)
                    }
                } label: {
                    Label("calendar", systemImage: "calendar")
                }
                .pickerStyle(.navigationLink)
                .onChange(of: calendar) { onCalendar() }
            } footer: {
                QuietText("calendar_hint")
            }
            Section(quiet: "about") {
                HStack(spacing: 12) {
                    Brand.logo.resizable().scaledToFit().frame(width: 36, height: 36).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(verbatim: "StarkLLM \(Self.version)").font(.headline)
                        Text("about_open_source_ios").font(.footnote).foregroundStyle(Brand.quiet)
                    }
                }
                .accessibilityElement(children: .combine)
            }
        }
        .labelStyle(RowLabelStyle())
        .navigationTitle(Text("nav_settings"))
        .modifier(TitleSize())
        .alert("permission_title", isPresented: $reminders.denied) {
            Button("open_settings") { if let url = URL(string: UIApplication.openNotificationSettingsURLString) { openURL(url) } }
            Button("cancel", role: .cancel) {}
        } message: {
            Text("permission_notifications_ios")
        }
    }

    static func name(of choice: CalendarChoice) -> LocalizedStringKey {
        switch choice {
        case .auto: "calendar_auto"
        case .gregory: "calendar_gregory"
        case .persian: "calendar_persian"
        case .islamic: "calendar_islamic"
        }
    }

    static var version: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "" }
}
