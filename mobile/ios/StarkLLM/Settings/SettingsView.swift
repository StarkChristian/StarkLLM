import SwiftUI

/// Settings: the app lock, the reminders, the text, the calendar, the language and what the app is
struct SettingsView: View {
    let lock: AppLock
    @Bindable var reminders: Reminders
    @Environment(\.openURL) private var openURL
    @State private var desk = MailDesk()
    @Environment(\.dynamicTypeSize) private var size
    @ScaledMetric(relativeTo: .headline) private var logo = 36.0
    @AppStorage(CalendarChoice.key) private var calendar = CalendarChoice.auto.rawValue
    @AppStorage(TextLook.fontKey) private var font = TextFont.system.rawValue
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
                    VStack(alignment: .leading, spacing: 6) {
                        QuietText("reminders_hint_ios")
                        if reminders.isOn, reminders.plansAhead { QuietText("reminders_ahead_hint") }
                    }
                }
                Section {
                    TextSizeRow()
                    NavigationLink {
                        FontPage(choice: $font)
                    } label: {
                        let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
                        layout {
                            Label("font", systemImage: "textformat")
                            if !size.isAccessibilitySize { Spacer() }
                            (TextFont(rawValue: font) ?? .system).name.foregroundStyle(Brand.quiet)
                        }
                    }
                    .accessibilityIdentifier("settings_font")
                } footer: {
                    VStack(alignment: .leading, spacing: 6) {
                        // the sample: the footer is in the chosen size and font
                        // the footer's own style, also in a bundled font (which would make it body text)
                        Text("text_sample").appFont(.footnote).foregroundStyle(Color.primary)
                        QuietText("text_size_hint_ios")
                    }
                }
                Section {
                    NavigationLink {
                        CalendarPage(choice: $calendar)
                    } label: {
                        let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
                        layout {
                            Label("calendar", systemImage: "calendar")
                            if !size.isAccessibilitySize { Spacer() }
                            CalendarRow(choice: CalendarChoice.of(calendar))
                        }
                    }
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
                            Text(verbatim: "StarkLLM \(Self.version)").appFont(.headline)
                            Text("about_open_source_ios").appFont(.footnote).foregroundStyle(Brand.quiet)
                        }
                    }
                    .accessibilityElement(children: .combine)
                    ContactLine(desk: desk)
                    if desk.noAccount { NoMailAccount(desk: desk) }
                }
            }
            .themedRows()
        }
        .modifier(ShowsAddress(desk: desk))
        .labelStyle(RowLabelStyle())
        .navigationTitle(Text("nav_settings"))
        .modifier(TitleSize())
        .mail(desk)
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

/// The calendar is chosen on a page of its own. The system's page for a picker does not take the theme: it was black
private struct CalendarPage: View {
    @Binding var choice: String
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        List {
            ForEach(CalendarChoice.allCases) { c in
                let on = c == CalendarChoice.of(choice)
                Button { choice = c.rawValue; dismiss() } label: {
                    HStack {
                        CalendarRow(choice: c)
                        Spacer()
                        if on { Image(systemName: "checkmark").foregroundStyle(.tint).accessibilityHidden(true) }
                    }
                    .contentShape(.rect)
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(on ? .isSelected : [])
            }
            .themedRows()
        }
        .themedScreen()
        .navigationTitle(Text("calendar"))
        .navigationBarTitleDisplayMode(.inline)
    }
}

/// The size of the text, 85 to 200 percent (TextLook): one step smaller or bigger, the slider, and back to normal.
/// It applies at once, to the whole app.
private struct TextSizeRow: View {
    @AppStorage(TextLook.sizeKey) private var percent = TextLook.defaultSize
    @Environment(\.dynamicTypeSize) private var size
    @ScaledMetric(relativeTo: .body) private var button = 44.0

    var body: some View {
        let current = TextLook.size(of: percent)
        let at = TextLook.sizes.firstIndex(of: current) ?? 0
        let shown = Text(Double(current) / 100, format: .percent)
        VStack(alignment: .leading, spacing: 8) {
            let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
            layout {
                Label("text_size", systemImage: "textformat.size")
                if !size.isAccessibilitySize { Spacer() }
                shown.foregroundStyle(Brand.quiet).monospacedDigit()
            }
            .accessibilityHidden(true)
            HStack(spacing: 4) {
                Button { percent = TextLook.step(current, -1) } label: {
                    Image(systemName: "textformat.size.smaller").frame(minWidth: min(button, 60), minHeight: 44)
                }
                .disabled(at == 0)
                .accessibilityLabel(Text("smaller_text"))
                Slider(value: Binding(get: { Double(at) }, set: { percent = TextLook.sizes[min(max(Int($0.rounded()), 0), TextLook.sizes.count - 1)] }),
                       in: 0...Double(TextLook.sizes.count - 1), step: 1)
                    .accessibilityLabel(Text("text_size"))
                    .accessibilityValue(shown)
                    .accessibilityIdentifier("text_size")
                Button { percent = TextLook.step(current, 1) } label: {
                    Image(systemName: "textformat.size.larger").frame(minWidth: min(button, 60), minHeight: 44)
                }
                .disabled(at == TextLook.sizes.count - 1)
                .accessibilityLabel(Text("bigger_text"))
            }
            if current != TextLook.defaultSize {
                Button("normal_size") { percent = TextLook.defaultSize }
                    .buttonStyle(.bordered)
                    .modifier(ButtonShape())
                    .accessibilityIdentifier("normal_size")
            }
        }
        // several buttons in one row of the list: each takes only its own taps
        .buttonStyle(.borderless)
    }
}

/// The font is chosen on a page of its own, each with a sample in it. It applies at once; the page stays open, so the
/// next one can be tried.
private struct FontPage: View {
    @Binding var choice: String
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        List {
            Section {
                ForEach(TextFont.allCases) { font in
                    let on = font == (TextFont(rawValue: choice) ?? .system)
                    Button { choice = font.rawValue } label: {
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                font.name.foregroundStyle(Color.primary)
                                Text(verbatim: "Aa Bb Cc 123").font(font.font(.title3, size: size)).foregroundStyle(Brand.quiet)
                                    .accessibilityHidden(true)
                            }
                            Spacer()
                            if on { Image(systemName: "checkmark").foregroundStyle(.tint).accessibilityHidden(true) }
                        }
                        .contentShape(.rect)
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(on ? .isSelected : [])
                    .accessibilityIdentifier("font_" + font.rawValue)
                }
            } footer: {
                QuietText("font_hint")
            }
            .themedRows()
        }
        .themedScreen()
        .navigationTitle(Text("font"))
        .navigationBarTitleDisplayMode(.inline)
    }
}

/// a calendar and today's date in it
private struct CalendarRow: View {
    let choice: CalendarChoice

    var body: some View {
        VStack(alignment: .leading) {
            Text(SettingsView.name(of: choice)).foregroundStyle(Color.primary)
                .fixedSize(horizontal: false, vertical: true)     // the list cuts it with the largest text
            let today = Dates.show(Date(), calendar: choice)
            Text(verbatim: today).lineLimit(Dates.breaks(today) ? nil : 1).minimumScaleFactor(0.6).appFont(.footnote).foregroundStyle(Brand.quiet)
                .accessibilityLabel(Text(verbatim: Dates.spoken(Date(), calendar: choice)))
        }
    }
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
