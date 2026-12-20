import SwiftUI

/// Settings: the app lock, the reminders and what the app is
struct SettingsView: View {
    let lock: AppLock
    @Bindable var reminders: Reminders
    @Environment(\.openURL) private var openURL
    @Environment(\.dynamicTypeSize) private var size
    @ScaledMetric(relativeTo: .headline) private var logo = 36.0
    @AppStorage(CalendarChoice.key) private var calendar = CalendarChoice.auto.rawValue
    /// the widget shows dates too
    var onCalendar: () -> Void = {}

    var body: some View {
        let available = lock.available
        Form {
            Group {
                Section {
                    SwitchRow("app_lock", image: "lock", isOn: Binding(get: { lock.isOn }, set: { on in Task { await lock.set(on) } }))
                    .disabled(!available || lock.asking)
                } footer: {
                    QuietText(available ? "app_lock_hint_ios" : "app_lock_unavailable_ios")
                }
                Section {
                    SwitchRow("reminders", image: "bell", isOn: Binding(get: { reminders.isOn }, set: { on in Task { await reminders.set(on) } }))
                } footer: {
                    QuietText("reminders_hint_ios")
                }
                Section {
                    Picker(selection: $calendar) {
                        ForEach(CalendarChoice.allCases) { choice in
                            VStack(alignment: .leading) {
                                Text(Self.name(of: choice)).foregroundStyle(Color.primary)
                                    .fixedSize(horizontal: false, vertical: true)     // the list cuts it with the largest text
                                let today = Dates.show(Date(), calendar: choice)
                                Text(verbatim: today).lineLimit(Dates.breaks(today) ? nil : 1).minimumScaleFactor(0.6).font(.footnote).foregroundStyle(Brand.quiet)
                            }
                            .tag(choice.rawValue)
                        }
                    } label: {
                        Label("calendar", systemImage: "calendar")
                    }
                    .pickerStyle(.navigationLink)
                    .accessibilityIdentifier("settings_calendar")
                    .onChange(of: calendar) { onCalendar() }
                } footer: {
                    QuietText("calendar_hint")
                }
                Section {
                    Button { if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) } } label: {
                        Label {
                            let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
                            layout {
                                Text("language").foregroundStyle(Color.primary)
                                if !size.isAccessibilitySize { Spacer() }
                                Text(verbatim: Self.languageName).foregroundStyle(Brand.quiet)
                            }
                        } icon: {
                            Image(systemName: "globe")
                        }
                    }
                    .accessibilityIdentifier("settings_language")
                } footer: {
                    QuietText("language_hint_ios")
                }
                Section(quiet: "about") {
                    let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 12)) : AnyLayout(HStackLayout(spacing: 12))
                    layout {
                        Brand.logo.resizable().scaledToFit().frame(width: logo, height: logo).accessibilityHidden(true)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(verbatim: "StarkLLM \(Self.version)").font(.headline)
                            Text("about_open_source_ios").font(.footnote).foregroundStyle(Brand.quiet)
                        }
                    }
                    .accessibilityElement(children: .combine)
                }
            }
            .themedRows()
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

    /// the app's language, in that language; it is chosen on the app's page of the iPhone's settings
    static var languageName: String {
        let code = Bundle.main.preferredLocalizations.first ?? "en"
        let name = Locale(identifier: code).localizedString(forIdentifier: code) ?? code
        return name.prefix(1).uppercased() + name.dropFirst()
    }

    static var version: String { Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "" }
}

/// A switch; with the largest text under its name, which then has the whole width
private struct SwitchRow: View {
    let key: LocalizedStringKey
    let image: String
    @Binding var isOn: Bool
    @Environment(\.dynamicTypeSize) private var size

    init(_ key: LocalizedStringKey, image: String, isOn: Binding<Bool>) {
        self.key = key
        self.image = image
        _isOn = isOn
    }

    var body: some View {
        if size.isAccessibilitySize {
            VStack(alignment: .leading) {
                Label(key, systemImage: image).labelStyle(RowLabelStyle()).accessibilityHidden(true)
                Toggle(key, isOn: $isOn).labelsHidden()
            }
        } else {
            Toggle(isOn: $isOn) { Label(key, systemImage: image).labelStyle(RowLabelStyle()) }
        }
    }
}
