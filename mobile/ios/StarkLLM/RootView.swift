import SwiftUI

/// The app shell: the four main places of the Android app's drawer as tabs. The screens come in later pull requests;
/// until a PC is paired, Home shows how to pair.
struct RootView: View {
    let store: LinkStore
    let reminders: Reminders
    @State private var pc: PCModel?
    @State private var tab = Tab.home
    @State private var pairing = false
    @State private var queue: QuestionQueue
    @State private var kept: KeptData
    @State private var lock: AppLock
    @State private var widget: WidgetFeed
    @Environment(\.scenePhase) private var scenePhase
    /// why the PC is gone (it said that this device is no longer paired)
    @State private var unpairedNotice: String?
    /// the demo is shown (sample data, no PC)
    @State private var demo = false

    init(store: LinkStore, reminders: Reminders, queue: @autoclosure () -> QuestionQueue = .live(),
         kept: @autoclosure () -> KeptData = .live(),
         lock: @autoclosure () -> AppLock = .live(), widget: @autoclosure () -> WidgetFeed = WidgetFeed()) {
        self.store = store
        self.reminders = reminders
        _lock = State(initialValue: lock())
        _widget = State(initialValue: widget())
        _queue = State(initialValue: queue())
        _kept = State(initialValue: kept())
    }

    var body: some View {
        shell
        // a tap on the widget
        .onOpenURL { if $0 == WidgetData.openDeadlines, pc != nil { tab = .deadlines } }
        .onChange(of: scenePhase) { _, phase in
            // started in the background while the device was locked: the PC's token can be read only now
            if phase == .active { store.migrate() }
            if phase == .active, pc == nil { connect() }
            if phase == .background { reminders.plan() }
            pc?.setActive(phase == .active)
        }
        .sheet(isPresented: $pairing) {
            PairingView(model: PairingModel(store: store, deviceName: UIDevice.current.name), onPaired: switched)
        }
        // a tap on a reminder
        .onChange(of: ReminderTaps.shared.count) { if pc != nil { tab = .deadlines } }
        .alert(unpairedNotice ?? "", isPresented: Binding(get: { unpairedNotice != nil }, set: { if !$0 { unpairedNotice = nil } })) {
            Button("close") {}
        }
    }

    // The body in parts: as one expression it took the compiler of the CI runner too long

    /// the tabs with the lock and what VoiceOver is told
    private var shell: some View {
        tabs
        // the first frame, before the lock's own window is there
        .overlay { if lock.locked { AppTheme.current.bg.ignoresSafeArea() } }
        .background(LockWindow(lock: lock))
        .onAppear {
            if pc == nil { connect() }
            lock.onSwitch = { on in
                if on {
                    widget.lock()
                    reminders.hideShown()
                } else if let deadlines = pc?.deadlines { widget.update(deadlines, locked: false) }
            }
        }
        // VoiceOver does not notice a card that appears
        .onChange(of: pc?.notice) { _, text in Self.announce(text) }
        .onChange(of: pc?.info) { _, text in Self.announce(text) }
        .onChange(of: pc?.upload?.announcement) { _, text in Self.announce(text) }
    }

    private var tabs: some View {
        TabView(selection: $tab) {
            marked(homeTab)
                .tabItem { Label("nav_home", systemImage: "house") }
                .tag(Tab.home)
            marked(deadlinesTab)
                .tabItem { Label("nav_deadlines", systemImage: "calendar") }
                .tag(Tab.deadlines)
            marked(pcTab)
                .tabItem { Label { Text("nav_this_pc") } icon: { Brand.lucy } }
                .tag(Tab.pc)
            marked(settingsTab)
                .tabItem { Label("nav_settings", systemImage: "gearshape") }
                .tag(Tab.settings)
        }
    }

    /// the demo says on every screen that it is one, and ends there: inside each tab, so that the iPad's tab bar at the
    /// top stays above it
    /// above the screen, not over it: as an inset it lay over the navigation bar (its title and buttons)
    private func marked(_ screen: some View) -> some View {
        VStack(spacing: 0) {
            if demo { DemoBar(end: endDemo) }
            screen
        }
    }

    @ViewBuilder private var homeTab: some View {
        if let pc {
            HomeView(pc: pc, onDeadlines: { tab = .deadlines }).id(ObjectIdentifier(pc))
        } else {
            NavigationStack { PairIntroView(store: store, onPaired: connect, onDemo: startDemo).themedScreen() }
        }
    }

    private var deadlinesTab: some View {
        NavigationStack {
            Group {
                if let pc { DeadlinesView(pc: pc) } else { Placeholder(title: "nav_deadlines") }
            }
            .themedScreen()
        }
    }

    private var pcTab: some View {
        NavigationStack {
            Group {
                if let pc {
                    ThisPCView(pc: pc, pcs: pcs(pc), select: select, add: { pairing = true }, unpair: { forget(pc) })
                        .id(ObjectIdentifier(pc))
                } else {
                    Placeholder(title: "nav_this_pc")
                }
            }
            .themedScreen()
        }
    }

    private var settingsTab: some View {
        NavigationStack {
            SettingsView(lock: lock, reminders: reminders, onCalendar: {
                if let deadlines = pc?.deadlines { widget.update(deadlines, locked: lock.isOn) }
            })
            .themedScreen()
        }
    }

    private static func announce(_ text: String?) {
        if let text { AccessibilityNotification.Announcement(text).post() }
    }

    private enum Tab { case home, deadlines, pc, settings }

    private func pcs(_ pc: PCModel) -> [PairedPC] {
        let all = store.all
        return all.isEmpty ? [pc.pc] : all      // the demo has no stored pairing
    }

    /// another of the paired PCs
    private func select(_ other: PairedPC) {
        do { try store.select(other.id) } catch { return }
        switched()
    }

    /// what is shown of the PC before goes; its pairing, choices and waiting questions stay
    private func switched() {
        // a PC paired from the demo: the demo ends
        DemoChatService.end()
        pc?.retire()
        widget.clear()
        reminders.forget()
        connect()
    }

    private func connect() {
        // the share extension shows the same demo
        AppGroup.defaults?.set(DemoChatService.isOn, forKey: DemoChatService.key)
        demo = DemoChatService.isOn
        if DemoChatService.isOn {
            pc = PCModel(pc: DemoChatService.pc, service: DemoChatService(), prefs: UserDefaults(suiteName: "demo") ?? .standard,
                         queue: QuestionQueue(directory: FileManager.default.temporaryDirectory.appendingPathComponent("demo-queue"),
                                              keys: MemoryQueueKey()),
                         kept: DemoChatService.kept)
            feedWidget()
            return
        }
        guard let current = store.current else { pc = nil; return }
        let token = store.token(for: current)
        pc = PCModel.live(current, store: store, queue: queue, kept: kept) {
            // only the PC in use: a late answer of one that was used before does not unpair this one
            guard let pc, pc.pc.id == current.id else { return }
            // paired again while this was asked with the earlier token: the new pairing stays
            if let now = store.token(for: current), now != token { return switched() }
            unpairedNotice = pc.notice
            forget(pc)
        }
        feedWidget()
    }

    private func feedWidget() {
        pc?.onDeadlines = {
            widget.update($0, locked: lock.isOn)
            reminders.settle($0)
        }
    }

    private func startDemo() {
        DemoChatService.start()
        tab = .home
        connect()
    }

    private func endDemo() {
        DemoChatService.end()
        pc?.retire()
        widget.clear()
        reminders.forget()
        tab = .home
        connect()
    }

    private func forget(_ old: PCModel) {
        // "Unpair" in the demo ends it; there is no pairing to remove
        if demo { return endDemo() }
        old.onDeadlines = nil
        old.forgetChoices()
        widget.clear()
        reminders.forget()
        try? store.remove(old.pc.id)
        if store.all.isEmpty {
            queue.destroy()
            kept.destroy()
        }
        connect()
    }
}

/// How to pair (the Android app's pairing screen, `ui/Pairing.kt`); the scan button comes with the protocol client.
/// On an iPad (or any wide window) the text keeps a readable width in the middle instead of running across the screen.
struct PairIntroView: View {
    @Environment(\.appTheme) private var theme
    let store: LinkStore
    var onPaired: () -> Void = {}
    var onDemo: () -> Void = {}
    @State private var pairing = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Brand.logo
                    .resizable()
                    .scaledToFit()
                    .frame(width: 96, height: 96)
                    .frame(maxWidth: .infinity)
                    .accessibilityHidden(true)
                Text("pair_title")
                    .font(.largeTitle.bold())
                    .accessibilityAddTraits(.isHeader)
                Text("pair_subtitle_ios")
                    .font(.title3)
                    .foregroundStyle(Brand.quiet)
                VStack(alignment: .leading, spacing: 14) {
                    Step(number: 1, text: "pair_step1")
                    Step(number: 2, text: "pair_step2")
                    Step(number: 3, text: "pair_step3_ios")
                }
                Button {
                    pairing = true
                } label: {
                    Label("scan_button", systemImage: "qrcode.viewfinder").frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent).tint(theme.fill)
                .controlSize(.large)
                // without a PC: the app with sample letters (and App Review)
                VStack(spacing: 6) {
                    Button(action: onDemo) {
                        Label("demo_try", systemImage: "sparkles.rectangle.stack").frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered).tint(theme.tint)
                    .controlSize(.large)
                    .accessibilityHint(Text("demo_try_note"))
                    Text("demo_try_note")
                        .font(.footnote)
                        .foregroundStyle(Brand.quiet)
                        .multilineTextAlignment(.center)
                        .frame(maxWidth: .infinity)
                        .accessibilityHidden(true)
                }
            }
            .padding(24)
            .frame(maxWidth: Layout.readableWidth)
            .frame(maxWidth: .infinity)
        }
        .sheet(isPresented: $pairing) {
            PairingView(model: PairingModel(store: store, deviceName: UIDevice.current.name), onPaired: onPaired)
        }
    }
}

enum Layout {
    /// the widest a column of text gets (about 70 characters at the body size), on iPad and in landscape
    static let readableWidth: CGFloat = 640
}

private struct Step: View {
    @Environment(\.appTheme) private var theme
    let number: Int
    let text: LocalizedStringKey
    @ScaledMetric(relativeTo: .headline) private var side = 28.0

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(number, format: .number)
                .font(.headline)
                .foregroundStyle(.white)
                .frame(width: side, height: side)
                .background(Circle().fill(theme.fill))
                .accessibilityHidden(true)
            Text(text)
                .fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityElement(children: .combine)
    }
}

private struct Placeholder: View {
    let title: LocalizedStringKey

    var body: some View {
        Brand.logo
            .resizable()
            .scaledToFit()
            .frame(width: 64, height: 64)
            .opacity(0.4)
            .accessibilityHidden(true)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .navigationTitle(title)
    }
}

#Preview {
    RootView(store: LinkStore(directory: FileManager.default.temporaryDirectory, vault: MemoryVault()),
             reminders: Reminders(read: { nil }),
             queue: QuestionQueue(directory: FileManager.default.temporaryDirectory, keys: MemoryQueueKey()),
             kept: KeptData(directory: FileManager.default.temporaryDirectory, keys: MemoryQueueKey()))
}

/// The bar of the demo: on every screen, so a screenshot or a reviewer always sees that the data are samples
struct DemoBar: View {
    @Environment(\.appTheme) private var theme
    let end: () -> Void

    var body: some View {
        HStack(spacing: 10) {
            Label("demo_banner", systemImage: "sparkles")
                .font(.footnote.weight(.semibold))
                .lineLimit(1)
                .minimumScaleFactor(0.8)
            Spacer(minLength: 8)
            Button("demo_end", action: end)
                .font(.footnote.weight(.semibold))
                .buttonStyle(.bordered)
                .controlSize(.small)
                .tint(theme.tint)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
        .background(.bar)
        // at the largest text sizes it took a quarter of the screen above every page: the bar grows only so far
        // (VoiceOver reads it in full; a long press shows the large content viewer)
        .dynamicTypeSize(...DynamicTypeSize.xxLarge)
        .accessibilityShowsLargeContentViewer()
        .accessibilityElement(children: .contain)
    }
}
