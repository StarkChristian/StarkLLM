import StarkCore
import SwiftUI

/// The side menu (the Android app's `ui/Drawer.kt`): the PC and its state, the big New chat button, search and the
/// workspace, the chats of that workspace by day (held long, one can be deleted), then the places.
struct SideMenu: View {
    let pc: PCModel?
    let pcs: [PairedPC]
    /// the top of the stack: its row is marked
    let current: AppRoute?
    /// nil: Today
    let go: (AppRoute?) -> Void
    let select: (PairedPC) -> Void
    let add: () -> Void
    @Environment(\.appTheme) private var theme
    @Environment(\.dynamicTypeSize) private var size
    @State private var query = ""
    @FocusState private var searching: Bool
    @State private var toDelete: ChatSummary?

    var body: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 10) {
                    Brand.logo.resizable().scaledToFit().frame(width: 30, height: 30).accessibilityHidden(true)
                    Text(verbatim: "StarkLLM").appFont(.title3, weight: .heavy).lineLimit(1).minimumScaleFactor(0.5).accessibilityAddTraits(.isHeader)
                }
                .padding(.horizontal, 8).padding(.vertical, 10)
                if let pc { paired(pc) }
                Divider().padding(.vertical, 8)
                place("home_title", id: "home", on: current == nil, route: nil) { Image(systemName: "house") }
                if let pc {
                    place("nav_documents", id: "documents", on: current == .documents, count: pc.inboxCount, route: .documents) {
                        Image(systemName: "doc.text")
                    }
                    place("nav_deadlines", id: "deadlines", on: current == .deadlines, count: pc.deadlines.map { openDeadlines($0).count },
                          route: .deadlines) { Image(systemName: "calendar") }
                    place("nav_this_pc", id: "pc", on: current == .pc, route: .pc) { Brand.lucyIcon(size: 22, reachable: pc.reachable) }
                    place("nav_privacy", id: "privacy", on: current == .privacy, route: .privacy) { Image(systemName: "lock.shield") }
                }
                place("nav_guide", id: "help", on: current == .help, route: .help) { Image(systemName: "questionmark.circle") }
                place("nav_settings", id: "settings", on: current == .settings, route: .settings) { Image(systemName: "gearshape") }
            }
            .padding(.horizontal, 12)
            .padding(.bottom, 24)
        }
        .scrollDismissesKeyboard(.immediately)
        .task(id: pc?.workspace?.id) {
            if let pc, pc.workspacesRead, let ws = pc.workspace { await pc.loadChats(ws) }
        }
        .alert("delete_chat", isPresented: Binding(get: { toDelete != nil }, set: { if !$0 { toDelete = nil } }), presenting: toDelete) { chat in
            Button("delete", role: .destructive) {
                guard let pc, let ws = pc.workspace else { return }
                Task {
                    await pc.delete(chat, in: ws)
                    // the open chat is gone: Today, not an empty page
                    if pc.chats[ws.id]?.contains(where: { $0.id == chat.id }) == false, openChat == chat.id { go(nil) }
                }
            }
            Button("cancel", role: .cancel) {}
        } message: { chat in
            Text(L.format("delete_chat_confirm", title(chat)))
        }
    }

    @ViewBuilder private func paired(_ pc: PCModel) -> some View {
        Menu {
            ForEach(pcs) { p in
                Button { if p.id != pc.pc.id { select(p) } } label: {
                    if p.id == pc.pc.id { Label(p.pcName, systemImage: "checkmark") } else { Text(verbatim: p.pcName) }
                }
            }
            Button("add_pc", systemImage: "plus", action: add)
        } label: {
            withIcon(spacing: 10) {
                Brand.lucyIcon(reachable: pc.reachable)
            } text: {
                VStack(alignment: .leading, spacing: 2) {
                    Text(verbatim: pc.pc.pcName).appFont(.subheadline, weight: .semibold).foregroundStyle(Color.primary)
                    Text(pc.connectionText).appFont(.footnote).foregroundStyle(Brand.quiet)
                }
                .multilineTextAlignment(.leading)
            } end: {
                Image(systemName: "chevron.down").appFont(.footnote).foregroundStyle(Brand.quiet).accessibilityHidden(true)
            }
            .padding(.horizontal, 12).padding(.vertical, 8)
            .frame(minHeight: 44)
            .background(theme.bg, in: .rect(cornerRadius: 14))
        }
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("menu_pcs")
        // the first thing in the menu that does something (owner, 14 December: it must be easy to find)
        Button { if let ws = pc.workspace { go(.chat(pc.newChat(in: ws))) } } label: {
            Label("new_chat", systemImage: "square.and.pencil").appFont(.headline).foregroundStyle(.white)
                .frame(maxWidth: .infinity, minHeight: 52)
                .background(theme.fill, in: .rect(cornerRadius: 14))
        }
        .buttonStyle(.plain)
        .opacity(pc.workspace == nil ? 0.5 : 1)
        .disabled(pc.workspace == nil)
        .accessibilityIdentifier("menu_new_chat")
        .padding(.vertical, 8)
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").foregroundStyle(Brand.quiet).allowsHitTesting(false).textSizeLimit(...DynamicTypeSize.accessibility1).accessibilityHidden(true)
            TextField("search_chats", text: $query, prompt: Text(verbatim: ""))
                .accessibilityLabel(Text("search_chats"))
                // the system keeps the hint on one line: tiny with the largest text
                .overlay(alignment: .leading) {
                    if query.isEmpty {
                        Text("search_chats").foregroundStyle(Brand.quiet).lineLimit(2).minimumScaleFactor(0.4).allowsHitTesting(false).accessibilityHidden(true)
                    }
                }
                .autocorrectionDisabled()
                .submitLabel(.search)
                .accessibilityIdentifier("menu_search")
                .focused($searching)
        }
        .padding(.horizontal, 12)
        .frame(minHeight: 44)
        // the whole box takes the tap, not only its line of text; behind the field, so that VoiceOver reads the field as it is
        .background { Color.clear.contentShape(.rect).onTapGesture { searching = true }.accessibilityHidden(true) }
        .background(theme.bg, in: .rect(cornerRadius: 12))
        if let workspaces = pc.workspaces, let workspace = pc.workspace {
            Menu {
                Picker("workspaces", selection: Binding(get: { workspace.id }, set: { pc.workspaceID = $0 })) {
                    ForEach(workspaces) { Text(verbatim: L.workspaceName($0.name)).tag($0.id) }
                }
            } label: {
                Label(L.workspaceName(workspace.name), systemImage: "folder").appFont(.footnote).lineLimit(size.isAccessibilitySize ? 2 : 1)
                    .padding(.horizontal, 12).frame(minHeight: 44)
            }
            .accessibilityLabel(Text("workspaces"))
            .accessibilityValue(Text(verbatim: L.workspaceName(workspace.name)))
            .accessibilityIdentifier("menu_workspace")
            chats(pc, in: workspace)
        }
    }

    @ViewBuilder private func chats(_ pc: PCModel, in workspace: Workspace) -> some View {
        if let all = pc.chats[workspace.id] {
            let groups = chatGroups(all, query: query, shown: L.chatTitle)
            if groups.isEmpty { Text(all.isEmpty ? "no_chats" : "no_chat_found").appFont(.footnote).foregroundStyle(Brand.quiet).padding(12) }
            ForEach(groups, id: \.day) { group in
                Text(LocalizedStringKey("chats_" + group.day.rawValue)).appFont(.footnote, weight: .semibold).foregroundStyle(Brand.quiet)
                    .padding(.horizontal, 12).padding(.top, 10)
                    .accessibilityAddTraits(.isHeader)
                ForEach(group.chats) { chat in
                    row(on: openChat == chat.id) { go(.chat(pc.open(chat, in: workspace))) } label: {
                        Text(verbatim: title(chat)).appFont(.subheadline).lineLimit(size.isAccessibilitySize ? 4 : 2).multilineTextAlignment(.leading)
                    }
                    .contextMenu {
                        if pc.canSend { Button("delete_chat", systemImage: "trash", role: .destructive) { toDelete = chat } }
                    }
                    // VoiceOver reads no menu behind a long press as actions of the row, so it gets one of its own
                    .accessibilityActions { if pc.canSend { Button("delete_chat") { toDelete = chat } } }
                    .accessibilityIdentifier("menu_chat")
                }
            }
        } else if pc.busy {
            Text("loading").appFont(.footnote).foregroundStyle(Brand.quiet).padding(12)
        } else {
            // never "no chats", which the app cannot know before the PC has answered
            Text("chats_unread").appFont(.footnote).foregroundStyle(Brand.quiet).padding(12).accessibilityIdentifier("chats_unread")
        }
    }

    private var openChat: Int? { if case .chat(let chat) = current { chat.chatID } else { nil } }

    private func title(_ chat: ChatSummary) -> String { L.chatTitle(chat.title) }

    /// a row: with very large text the icon and what ends the row stand above, so that the text has the whole width
    /// (a word that does not fit is broken anywhere)
    @ViewBuilder private func withIcon(spacing: CGFloat, @ViewBuilder _ icon: () -> some View, @ViewBuilder text: () -> some View,
                                       @ViewBuilder end: () -> some View) -> some View {
        if size.isAccessibilitySize {
            VStack(alignment: .leading, spacing: 4) {
                HStack { icon(); Spacer(minLength: 4); end() }
                text()
            }
        } else {
            HStack(spacing: spacing) { icon(); text(); Spacer(minLength: 4); end() }
        }
    }

    private func place(_ name: LocalizedStringKey, id: String, on: Bool, count: Int? = nil, route: AppRoute?,
                       @ViewBuilder icon: () -> some View) -> some View {
        let icon = icon()
        return row(on: on) { go(route) } label: {
            withIcon(spacing: 12) {
                icon.foregroundStyle(theme.tint).frame(minWidth: 26).textSizeLimit(...DynamicTypeSize.accessibility1)
            } text: {
                Text(name).multilineTextAlignment(.leading)
            } end: {
                if let count, count > 0 { Text(count, format: .number).appFont(.footnote).foregroundStyle(Brand.quiet) }
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("menu_" + id)
    }

    private func row(on: Bool, action: @escaping () -> Void, @ViewBuilder label: () -> some View) -> some View {
        Button(action: action) {
            label()
                .foregroundStyle(Color.primary)
                .fontWeight(on ? .semibold : nil)
                .padding(.horizontal, 12).padding(.vertical, 8)
                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                .background(on ? theme.tint.opacity(0.18) : .clear, in: .rect(cornerRadius: 12))
                .contentShape(.rect(cornerRadius: 12))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? .isSelected : [])
    }
}
