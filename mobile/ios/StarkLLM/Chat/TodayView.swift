import StarkCore
import SwiftUI

/// Today, the screen the app opens with (chat page F, the Android app's `ui/Today.kt`): what is next at a glance, and
/// one clear way to start, the big New chat button. Questions are asked in a chat; workspaces and all chats are in the
/// side menu.
struct TodayView: View {
    @Bindable var pc: PCModel
    /// what lies over Today
    @Binding var path: [AppRoute]
    /// nil: the menu stands beside the screen, and its New chat button is always there
    @Environment(\.openMenu) private var openMenu
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        List {
            Group {
                NoticeRow(pc: pc)
                Section {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(verbatim: Dates.show(Date())).appFont(.footnote, weight: .semibold).foregroundStyle(.tint)
                            .accessibilityLabel(Text(verbatim: Dates.spoken(Date())))
                        Text(greeting).appFont(.title2, weight: .bold).accessibilityAddTraits(.isHeader)
                    }
                    Label {
                        VStack(alignment: .leading) {
                            Text(verbatim: pc.pc.pcName)
                            Text(pc.connectionText).appFont(.footnote).foregroundStyle(Brand.quiet)
                        }
                    } icon: {
                        Brand.lucyIcon(reachable: pc.reachable)
                    }
                    .accessibilityElement(children: .combine)
                }
                WaitingSection(pc: pc) { path.append(.chat($0)) }
                if UIImagePickerController.isSourceTypeAvailable(.camera) {
                    Section { PhotographLetter(pc: pc) }
                }
                if let deadlines = pc.deadlines { next(openDeadlines(deadlines)) }
                NewDocumentsSection(pc: pc) { path.append(.documents) }
                if !pc.recent.isEmpty {
                    Section(quiet: "recent_chats") {
                        ForEach(pc.recent.prefix(2)) { r in
                            Button { path.append(.chat(pc.open(r.chat, in: r.workspace))) } label: { chatRow(r) }
                        }
                    }
                }
            }
            .themedRows()
        }
        .labelStyle(RowLabelStyle())
        .themedScreen()
        .refreshable { await pc.refresh() }
        .navigationTitle(Text("home_title"))
        .navigationBarTitleDisplayMode(.inline)
        .safeAreaInset(edge: .bottom) { bottom }
        .modifier(NoticeAtBottom(pc: pc, atBottom: false))
        .task { if !pc.workspacesRead { await pc.refresh() } }
        .onChange(of: pc.workspace?.id) { Task { await pc.chosenWorkspaceChanged() } }
    }

    /// the next two or three; the heading leads to all of them
    private func next(_ open: [Deadline]) -> some View {
        Section {
            if open.isEmpty { Text("no_deadlines").foregroundStyle(Brand.quiet) }
            if pc.deadlinesKept { QuietText("deadlines_kept_ios") }
            ForEach(open.prefix(3)) { d in
                Button { path.append(.deadlines) } label: {
                    VStack(alignment: .leading, spacing: 2) {
                        DeadlineWhen(deadline: d)
                        Text(verbatim: L.line(d.shownTitle)).appFont(.footnote)
                    }
                    .foregroundStyle(Color.primary)
                }
            }
        } header: {
            Button { path.append(.deadlines) } label: {
                HStack(spacing: 6) {
                    Text("nav_deadlines")
                    Spacer()
                    if !open.isEmpty { Text(open.count, format: .number) }
                    Image(systemName: "chevron.forward").appFont(.footnote).accessibilityHidden(true)
                }
                .foregroundStyle(Brand.quiet)
                .frame(minHeight: 44)
                .contentShape(.rect)
            }
            .buttonStyle(.plain)
            .accessibilityElement(children: .combine)
            .accessibilityIdentifier("today_deadlines")
        }
    }

    private func chatRow(_ r: RecentChat) -> some View {
        Label {
            VStack(alignment: .leading) {
                Text(verbatim: L.chatTitle(r.chat.title)).lineLimit(2).foregroundStyle(Color.primary)
                Text(verbatim: L.workspaceName(r.workspace.name)).appFont(.footnote).foregroundStyle(Brand.quiet)
            }
        } icon: {
            Image(systemName: "bubble.left")
        }
    }

    private var bottom: some View {
        VStack(alignment: .leading, spacing: 4) {
            if !size.isAccessibilitySize { NoticeCard(pc: pc) }
            UploadCard(pc: pc)
            if openMenu != nil { NewChatBar(pc: pc) { path.append(.chat($0)) } }
        }
        .bottomBar()
    }

    private var greeting: LocalizedStringKey { Self.greeting(hour: DemoChatService.hour ?? Calendar.current.component(.hour, from: Date())) }

    /// by the hour: in the night (0 to 4) the plain "Hello", since "Good evening" reads wrong after midnight (and the
    /// Persian evening greeting means the afternoon)
    static func greeting(hour: Int) -> LocalizedStringKey {
        switch hour {
        case 5...10: "greeting_morning"
        case 18...23: "greeting_evening"
        default: "greeting_day"
        }
    }
}

/// The one clear way to start (owner, 14 December 2026): a big New chat button, and under it the workspace it asks in
struct NewChatBar: View {
    @Bindable var pc: PCModel
    let open: (ChatModel) -> Void
    @Environment(\.appTheme) private var theme
    @Environment(\.verticalSizeClass) private var height
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        Button(action: start) {
            HStack(spacing: 12) {
                Image(systemName: "square.and.pencil").appFont(.title3).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 1) {
                    Text("new_chat").appFont(.headline)
                    // very large text: cut after a few words, and it would take the room of the list above; VoiceOver still says it
                    if height != .compact, !size.isAccessibilitySize { Text("new_chat_hint").appFont(.footnote).lineLimit(2) }
                }
                .multilineTextAlignment(.leading)
            }
            .foregroundStyle(.white)
            .padding(.horizontal, 18).padding(.vertical, 8)
            .frame(maxWidth: .infinity, minHeight: 56, alignment: .leading)
            .background(theme.fill, in: .rect(cornerRadius: 16))
        }
        .buttonStyle(.plain)
        .opacity(pc.workspace == nil ? 0.5 : 1)
        .disabled(pc.workspace == nil)
        .accessibilityLabel(Text("new_chat"))
        .accessibilityHint(Text("new_chat_hint"))
        .accessibilityIdentifier("new_chat_button")
        .dynamicTypeSize(...DynamicTypeSize.accessibility3)
        if let workspaces = pc.workspaces, let current = pc.workspace {
            Menu {
                Picker("workspaces", selection: Binding(get: { current.id }, set: { pc.workspaceID = $0 })) {
                    ForEach(workspaces) { Text(verbatim: L.workspaceName($0.name)).tag($0.id) }
                }
            } label: {
                HStack(spacing: 6) {
                    // very large text: the whole width for the name
                    if !size.isAccessibilitySize { Text("asks_in").foregroundStyle(Brand.quiet) }
                    // no Label: inside a menu's button it got too little room and cut even a short name ("Bri…")
                    Image(systemName: "folder").accessibilityHidden(true)
                    Text(verbatim: L.workspaceName(current.name)).lineLimit(size.isAccessibilitySize ? 2 : 1).layoutPriority(1)
                    Image(systemName: "chevron.down").imageScale(.small).accessibilityHidden(true)
                }
                .appFont(.footnote)
                .padding(.horizontal, 4)
                .frame(minHeight: 44)
            }
            .accessibilityLabel(Text("asks_in"))
            .accessibilityValue(Text(verbatim: L.workspaceName(current.name)))
            .accessibilityIdentifier("asks_in")
            // always in sight, so it must leave room for the page (as the notice does)
            .dynamicTypeSize(...DynamicTypeSize.accessibility3)
        }
    }

    private func start() {
        guard let ws = pc.workspace else { return }
        let chat = pc.newChat(in: ws)
        #if DEBUG
        chat.input = DemoChatService.input
        #endif
        open(chat)
    }
}
