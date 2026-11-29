import StarkCore
import SwiftUI

/// Home of a paired PC: ask at once, the newest chats, the workspaces (the Android app's home; its deadlines and
/// documents come with their screens)
struct HomeView: View {
    @Bindable var pc: PCModel
    var onDeadlines: () -> Void = {}
    var onUnpair: () -> Void
    @State private var path = NavigationPath()
    @State private var input = ""
    @State private var confirmUnpair = false

    var body: some View {
        NavigationStack(path: $path) {
            List {
                Section {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(greeting).font(.title2.bold()).accessibilityAddTraits(.isHeader)
                        Text("home_subtitle").foregroundStyle(.secondary)
                    }
                    Label {
                        VStack(alignment: .leading) {
                            Text(verbatim: pc.pc.pcName)
                            Text(pc.connectionText).font(.footnote).foregroundStyle(.secondary)
                        }
                    } icon: {
                        Image(systemName: "desktopcomputer").foregroundStyle(pc.hello == nil ? Color.secondary : Color.green)
                    }
                    .accessibilityElement(children: .combine)
                }
                WaitingSection(pc: pc) { path.append($0) }
                if UIImagePickerController.isSourceTypeAvailable(.camera) {
                    Section { PhotographLetter(pc: pc) }
                }
                if let deadlines = pc.deadlines {
                    Section("nav_deadlines") {
                        let next = openDeadlines(deadlines).prefix(3)
                        if next.isEmpty { Text("no_deadlines").foregroundStyle(.secondary) }
                        ForEach(next) { d in
                            Button(action: onDeadlines) {
                                VStack(alignment: .leading, spacing: 2) {
                                    DeadlineWhen(deadline: d)
                                    Text(verbatim: d.eventTitle).font(.footnote)
                                }
                                .foregroundStyle(Color.primary)
                            }
                        }
                    }
                }
                if pc.recent.isEmpty, pc.workspace != nil {
                    Section { Suggestions(ask: ask).listRowSeparator(.hidden) }
                }
                if !pc.recent.isEmpty {
                    Section("recent") {
                        ForEach(pc.recent) { r in
                            row(r.chat.title.isEmpty ? String(localized: "new_chat") : r.chat.title, detail: r.workspace.name,
                                image: "bubble.left") { path.append(pc.open(r.chat, in: r.workspace)) }
                        }
                    }
                }
                if let workspaces = pc.workspaces {
                    Section("workspaces") {
                        if workspaces.isEmpty { Text("no_workspaces").foregroundStyle(.secondary) }
                        ForEach(workspaces) { ws in
                            NavigationLink(value: ws) { Label(ws.name, systemImage: "folder") }
                        }
                    }
                }
                Section {
                    Button("unpair", role: .destructive) { confirmUnpair = true }
                }
            }
            .refreshable { await pc.refresh() }
            .navigationTitle(Text("nav_home"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { AskOptions(pc: pc) }
            .safeAreaInset(edge: .bottom) { askBar }
            .navigationDestination(for: Workspace.self) { ws in
                ChatsView(pc: pc, workspace: ws) { path.append($0) }
            }
            .navigationDestination(for: ChatModel.self) { ChatView(model: $0, pc: pc) }
            .confirmationDialog(Text("unpair"), isPresented: $confirmUnpair, titleVisibility: .visible) {
                Button("unpair", role: .destructive, action: onUnpair)
            } message: {
                Text("unpair_confirm")
            }
        }
        .task { if pc.workspaces == nil { await pc.refresh() } }
    }

    private var askBar: some View {
        VStack(alignment: .leading, spacing: 8) {
            NoticeCard(pc: pc)
            UploadCard(pc: pc)
            if let workspaces = pc.workspaces, let current = pc.workspace {
                Menu {
                    Picker("workspaces", selection: Binding(get: { current.id }, set: { pc.workspaceID = $0 })) {
                        ForEach(workspaces) { Text(verbatim: $0.name).tag($0.id) }
                    }
                } label: {
                    Label(current.name, systemImage: "folder").font(.footnote).lineLimit(1).frame(minHeight: 32)
                }
            }
            InputBar(pc: pc, workspace: pc.workspace, text: $input, answering: false, send: { ask(input) }, stop: {})
        }
        .padding(.horizontal, 12)
        .padding(.vertical, 8)
        .frame(maxWidth: Layout.readableWidth)
        .frame(maxWidth: .infinity)
        .background(.bar)
    }

    private func row(_ title: String, detail: String, image: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Label {
                VStack(alignment: .leading) {
                    Text(verbatim: title).lineLimit(2).foregroundStyle(Color.primary)
                    Text(verbatim: detail).font(.footnote).foregroundStyle(Color.secondary)
                }
            } icon: {
                Image(systemName: image)
            }
        }
    }

    /// a new chat in the chosen workspace; the field keeps the text when it was not sent
    private func ask(_ text: String) {
        guard let ws = pc.workspace else { return }
        let chat = pc.newChat(in: ws)
        chat.input = text
        guard chat.send() else { return }
        input = ""
        // else the keyboard comes back over the field when the chat closes again
        UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
        path.append(chat)
    }

    private var greeting: LocalizedStringKey {
        switch Calendar.current.component(.hour, from: Date()) {
        case 5...10: "greeting_morning"
        case 11...17: "greeting_day"
        default: "greeting_evening"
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
            Section("chats") {
                if let chats = pc.chats[workspace.id] {
                    if chats.isEmpty { Text("no_chats").foregroundStyle(.secondary) }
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
                    Text("loading").foregroundStyle(.secondary)
                }
            }
        }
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
