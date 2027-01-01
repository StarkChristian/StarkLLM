import SwiftUI

/// The app: its screens in one stack with the side menu (`AppShell`), and what goes with the paired PC. Until a PC is
/// paired, Home shows how to pair.
struct RootView: View {
    let store: LinkStore
    let reminders: Reminders
    @State private var pc: PCModel?
    /// what lies over Home
    @State private var path: [AppRoute] = []
    @State private var menu = false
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
    /// the pages of the first start were read or skipped, or a PC was paired
    @AppStorage(IntroView.key) private var introSeen = false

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
        .onOpenURL { if $0 == WidgetData.openDeadlines, pc != nil { go(.deadlines) } }
        // the day changes while the app is open, or the clock or the time zone is set: the deadlines are counted again
        .onReceive(NotificationCenter.default.publisher(for: .NSCalendarDayChanged)) { _ in pc?.dayChanged() }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.significantTimeChangeNotification)) { _ in pc?.dayChanged() }
        .onChange(of: scenePhase) { _, phase in
            // started in the background while the device was locked: the PC's token can be read only now
            if phase == .active { store.migrate() }
            if phase == .active, pc == nil { connect() }
            if phase == .active { openSharedText() }
            if phase == .background { reminders.plan() }
            pc?.setActive(phase == .active)
        }
        // the app has just been started: the workspace to ask in is known a moment later
        .onChange(of: pc?.workspace?.id) { openSharedText() }
        // with the app lock on it waits, still stored, until the person has opened the app
        .onChange(of: lock.hides) { openSharedText() }
        .sheet(isPresented: $pairing) {
            PairingView(model: PairingModel(store: store, deviceName: UIDevice.current.name), onPaired: switched)
        }
        // switched on away from home: the check then reached no PC
        .onChange(of: reminders.isOn) { planReminders() }
        // a tap on a reminder
        .onChange(of: ReminderTaps.shared.count) { if pc != nil { go(.deadlines) } }
        .alert(unpairedNotice ?? "", isPresented: Binding(get: { unpairedNotice != nil }, set: { if !$0 { unpairedNotice = nil } })) {
            Button("close") {}
        }
    }

    // The body in parts: as one expression it took the compiler of the CI runner too long

    /// the screens with the lock and what VoiceOver is told
    private var shell: some View {
        screens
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

    private var screens: some View {
        AppShell(open: $menu, atHome: path.isEmpty) {
            SideMenu(pc: pc, pcs: pc.map(pcs) ?? [], current: path.last, go: go, select: { menu = false; select($0) },
                     add: { menu = false; pairing = true })
                .id(pc.map(ObjectIdentifier.init))
        } content: {
            VStack(spacing: 0) {
                // the demo says on every screen that it is one, and ends there: above the screen, not over it (as an
                // inset it lay over the navigation bar, its title and buttons)
                if demo { DemoBar(end: endDemo) }
                stack
            }
        }
    }

    private var stack: some View {
        NavigationStack(path: $path) {
            home.menuButton().navigationDestination(for: AppRoute.self) { screen($0).themedScreen() }
        }
    }

    @ViewBuilder private var home: some View {
        if let pc {
            TodayView(pc: pc, path: $path).id(ObjectIdentifier(pc))
        } else if !introSeen {
            IntroView { introSeen = true }.themedScreen()
        } else {
            PairIntroView(store: store, onPaired: connect, onDemo: startDemo).themedScreen()
        }
    }

    @ViewBuilder private func screen(_ route: AppRoute) -> some View {
        if case .settings = route {
            SettingsView(lock: lock, reminders: reminders, onCalendar: {
                if let deadlines = pc?.deadlines { widget.update(deadlines, locked: lock.isOn) }
            })
            .menuButton()
        } else if case .help = route {
            GuideView().menuButton()
        } else if let pc {
            switch route {
            case .chat(let chat):
                // the new chat takes the place of the open one: Back leads where it led before
                ChatView(model: chat, pc: pc) { path = path.dropLast() + [.chat(pc.newChat(in: $0))] }.id(ObjectIdentifier(chat))
            case .documents:
                DocumentsView(pc: pc) {
                    // also the one the menu lists and later questions ask in, as after choosing it there
                    pc.workspaceID = $0.id
                    path.append(.chat(pc.newChat(in: $0)))
                }
                .menuButton()
            case .deadlines:
                DeadlinesView(pc: pc).menuButton()
            case .privacy:
                PrivacyView(pc: pc).menuButton()
            case .pc, .settings, .help:
                ThisPCView(pc: pc, pcs: pcs(pc), select: select, add: { pairing = true }, unpair: { forget(pc) },
                           privacy: { path.append(.privacy) }).menuButton()
            }
        }
    }

    /// from the side menu; nil: Today
    private func go(_ route: AppRoute?) {
        menu = false
        if path.last != route { path = route.map { [$0] } ?? [] }
    }

    /// A passage shared from another app: a new chat has it in its field, for a question about it. Nothing is sent.
    private func openSharedText() {
        guard scenePhase == .active, !lock.hides, let pc, let workspace = pc.workspace, let text = SharedText().take() else { return }
        let chat = pc.newChat(in: workspace)
        chat.input = text
        pairing = false
        go(.chat(chat))
    }

    private static func announce(_ text: String?) {
        if let text { AccessibilityNotification.Announcement(text).post() }
    }

    private func pcs(_ pc: PCModel) -> [PairedPC] {
        DemoChatService.listed(pc.pc, stored: store.all, demo: demo)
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
        // what is open belongs to the PC that was shown before; Settings belongs to none
        if path != [.settings], path != [.help] { path = [] }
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
        introSeen = true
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
        pc?.onRead = { planReminders() }
    }

    /// the reminder days of the PC in use, over whatever way it is reached now
    private func planReminders() {
        guard reminders.isOn, !demo, let pc else { return }
        Task { await reminders.planAhead { [service = pc.service] in try await service.deadlinesAhead() } }
    }

    private func startDemo() {
        DemoChatService.start()
        connect()
    }

    private func endDemo() {
        DemoChatService.end()
        pc?.retire()
        widget.clear()
        reminders.forget()
        path = []
        connect()
    }

    private func forget(_ old: PCModel) {
        // "Unpair" in the demo ends it; there is no pairing to remove
        if demo { return endDemo() }
        old.onDeadlines = nil
        old.onRead = nil
        old.forgetChoices()
        widget.clear()
        reminders.forget()
        try? store.remove(old.pc.id)
        if store.all.isEmpty {
            queue.destroy()
            kept.destroy()
            SharedText().remove()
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
                    .appFont(.largeTitle, weight: .bold)
                    .accessibilityAddTraits(.isHeader)
                Text("pair_subtitle_ios")
                    .appFont(.title3)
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
                        .appFont(.footnote)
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
    /// from this width on the side menu stands beside the screens (design/mobile-chat: "expanded")
    static let menuBeside: CGFloat = 840
    static let menuWidth: CGFloat = 330
}

private struct Step: View {
    @Environment(\.appTheme) private var theme
    let number: Int
    let text: LocalizedStringKey
    @ScaledMetric(relativeTo: .headline) private var side = 28.0

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(number, format: .number)
                .appFont(.headline)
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
                .appFont(.footnote, weight: .semibold)
                .lineLimit(1)
                .minimumScaleFactor(0.8)
            Spacer(minLength: 8)
            Button(action: end) {
                Text("demo_end").appFont(.footnote, weight: .semibold)
                    .foregroundStyle(theme.tint)
                    .padding(.horizontal, 10).padding(.vertical, 4)
                    .background(theme.tint.opacity(0.18), in: .capsule)
                    // a small button in a low bar, with room for a finger
                    .frame(minHeight: 44).contentShape(.rect)
            }
            .buttonStyle(.plain)
        }
        .padding(.horizontal, 16)
        .background(.bar)
        // at the largest text sizes it took a quarter of the screen above every page: the bar grows only so far
        // (VoiceOver reads it in full; a long press shows the large content viewer)
        .dynamicTypeSize(...DynamicTypeSize.xxLarge)
        .accessibilityShowsLargeContentViewer()
        .accessibilityElement(children: .contain)
    }
}
