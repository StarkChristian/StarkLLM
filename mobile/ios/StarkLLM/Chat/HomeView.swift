import StarkCore
import SwiftUI

/// Home of a paired PC: ask at once, the newest chats, the workspaces (the Android app's home; its deadlines and
/// documents come with their screens)
struct HomeView: View {
    @Bindable var pc: PCModel
    var onDeadlines: () -> Void = {}
    @State private var path = NavigationPath()
    @State private var input = Self.startInput
    /// asked before the PC's workspaces were loaded: sent as soon as they are there
    @State private var held: String?

    #if DEBUG
    private static var startInput: String { DemoChatService.input }
    #else
    private static let startInput = ""
    #endif
    @Environment(\.verticalSizeClass) private var height

    var body: some View {
        NavigationStack(path: $path) {
            List {
                Group {
                    Section {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(greeting).font(.title2.bold()).accessibilityAddTraits(.isHeader)
                            Text("home_subtitle").foregroundStyle(Brand.quiet)
                        }
                        Label {
                            VStack(alignment: .leading) {
                                Text(verbatim: pc.pc.pcName)
                                Text(pc.connectionText).font(.footnote).foregroundStyle(Brand.quiet)
                            }
                        } icon: {
                            Brand.lucyIcon(reachable: pc.reachable)
                        }
                        .accessibilityElement(children: .combine)
                    }
                    WaitingSection(pc: pc) { path.append($0) }
                    if UIImagePickerController.isSourceTypeAvailable(.camera) {
                        Section { PhotographLetter(pc: pc) }
                    }
                    if let deadlines = pc.deadlines {
                        Section(quiet: "nav_deadlines") {
                            let next = openDeadlines(deadlines).prefix(3)
                            if next.isEmpty { Text("no_deadlines").foregroundStyle(Brand.quiet) }
                            if pc.deadlinesKept { QuietText("deadlines_kept_ios") }
                            ForEach(next) { d in
                                Button(action: onDeadlines) {
                                    VStack(alignment: .leading, spacing: 2) {
                                        DeadlineWhen(deadline: d)
                                        Text(verbatim: L.line(d.shownTitle)).font(.footnote)
                                    }
                                    .foregroundStyle(Color.primary)
                                }
                            }
                        }
                    }
                    NewDocumentsSection(pc: pc)
                    if pc.recent.isEmpty, pc.workspace != nil {
                        Section { Suggestions(ask: ask).listRowSeparator(.hidden) }
                    }
                    if !pc.recent.isEmpty {
                        Section(quiet: "recent") {
                            ForEach(pc.recent) { r in
                                row(r.chat.title.isEmpty ? String(localized: "new_chat") : r.chat.title, detail: r.workspace.name,
                                    image: "bubble.left") { path.append(pc.open(r.chat, in: r.workspace)) }
                            }
                        }
                    }
                    if let workspaces = pc.workspaces {
                        Section(quiet: "workspaces") {
                            if workspaces.isEmpty { Text("no_workspaces").foregroundStyle(Brand.quiet) }
                            ForEach(workspaces) { ws in
                                NavigationLink(value: ws) { Label(ws.name, systemImage: "folder") }
                            }
                        }
                    }
                }
                .themedRows()
            }
            .labelStyle(RowLabelStyle())
            .themedScreen()
            .refreshable { await pc.refresh() }
            .navigationTitle(Text("nav_home"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("new_chat", systemImage: "square.and.pencil") {
                        if let ws = pc.workspace { path.append(pc.newChat(in: ws)) }
                    }
                    .disabled(pc.workspace == nil)
                    .accessibilityIdentifier("new_chat_button")
                }
                AskOptions(pc: pc, withWorkspace: height == .compact)
            }
            .safeAreaInset(edge: .bottom) { askBar }
            .navigationDestination(for: Workspace.self) { ws in
                ChatsView(pc: pc, workspace: ws) { path.append($0) }.themedScreen()
            }
            .navigationDestination(for: ChatModel.self) { chat in
                ChatView(model: chat, pc: pc) { ws in
                    // the new chat takes the place of the open one: Back leads where it led before
                    if !path.isEmpty { path.removeLast() }
                    path.append(pc.newChat(in: ws))
                }
                .themedScreen()
            }
        }
        .task { if !pc.workspacesRead { await pc.refresh() } }
        .onChange(of: pc.workspace?.id) { _, id in
            Task { await pc.chosenWorkspaceChanged() }
            guard id != nil, let text = held else { return }
            held = nil
            if pc.info == String(localized: "ask_waits_for_pc") { pc.info = nil }
            ask(text)
        }
    }

    private var askBar: some View {
        VStack(alignment: .leading, spacing: 8) {
            NoticeCard(pc: pc)
            UploadCard(pc: pc)
            if height != .compact, let workspaces = pc.workspaces, let current = pc.workspace {
                Menu {
                    Picker("workspaces", selection: Binding(get: { current.id }, set: { pc.workspaceID = $0 })) {
                        ForEach(workspaces) { Text(verbatim: $0.name).tag($0.id) }
                    }
                } label: {
                    Label(current.name, systemImage: "folder").font(.footnote).lineLimit(1).frame(minHeight: 44)
                }
                .accessibilityLabel(Text("workspaces"))
                .accessibilityValue(Text(verbatim: current.name))
            }
            InputBar(pc: pc, workspace: pc.workspace, text: $input, answering: false, send: { ask(input) }, stop: {})
        }
        .bottomBar()
    }

    private func row(_ title: String, detail: String, image: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Label {
                VStack(alignment: .leading) {
                    Text(verbatim: title).lineLimit(2).foregroundStyle(Color.primary)
                    Text(verbatim: detail).font(.footnote).foregroundStyle(Brand.quiet)
                }
            } icon: {
                Image(systemName: image)
            }
        }
    }

    /// a new chat in the chosen workspace; the field keeps the text when it was not sent
    private func ask(_ text: String) {
        guard let ws = pc.workspace else {
            if pc.workspaces?.isEmpty == true {
                pc.notice = String(localized: "no_workspaces")
            } else {
                // still loading (away from home it takes a few seconds): it goes out on its own, the field keeps it
                held = text
                pc.info = String(localized: "ask_waits_for_pc")
                if pc.workspaces == nil { Task { await pc.refresh() } }
            }
            return
        }
        let chat = pc.newChat(in: ws)
        chat.input = text
        guard chat.send() else { return }
        input = ""
        // else the keyboard comes back over the field when the chat closes again
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
        path.append(chat)
    }

    private var greeting: LocalizedStringKey { Self.greeting(hour: Calendar.current.component(.hour, from: Date())) }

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

/// The chats of a workspace
struct ChatsView: View {
    @Bindable var pc: PCModel
    let workspace: Workspace
    let open: (ChatModel) -> Void
    @State private var toDelete: ChatSummary?

    var body: some View {
        List {
            Group {
                Section(quiet: "chats") {
                    if let chats = pc.chats[workspace.id] {
                        if chats.isEmpty { Text("no_chats").foregroundStyle(Brand.quiet) }
                        ForEach(chats) { chat in
                            Button { open(pc.open(chat, in: workspace)) } label: {
                                Label { Text(verbatim: title(chat)).foregroundStyle(Color.primary) } icon: { Image(systemName: "bubble.left") }
                            }
                            .swipeActions {
                                if pc.canSend {
                                    Button("delete_chat", systemImage: "trash") { toDelete = chat }.tint(.red)
                                }
                            }
                        }
                    } else if pc.busy {
                        Text("loading").foregroundStyle(Brand.quiet)
                    }
                }
            }
            .themedRows()
        }
        .labelStyle(RowLabelStyle())
        .refreshable { await pc.loadChats(workspace) }
        .navigationTitle(workspace.name)
        .safeAreaInset(edge: .bottom) { NoticeCard(pc: pc).padding(.horizontal, 12) }
        .toolbar {
            Button("new_chat", systemImage: "square.and.pencil") { open(pc.newChat(in: workspace)) }
        }
        .onAppear { Task { await pc.loadChats(workspace) } }
        .alert("delete_chat", isPresented: Binding(get: { toDelete != nil }, set: { if !$0 { toDelete = nil } }),
               presenting: toDelete) { chat in
            Button("delete", role: .destructive) { Task { await pc.delete(chat, in: workspace) } }
            Button("cancel", role: .cancel) {}
        } message: { chat in
            Text(L.format("delete_chat_confirm", title(chat)))
        }
    }

    private func title(_ chat: ChatSummary) -> String { chat.title.isEmpty ? String(localized: "new_chat") : chat.title }
}
