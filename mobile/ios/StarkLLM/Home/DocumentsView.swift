import StarkCore
import SwiftUI

/// The documents the PC read last, the photo button, and the workspaces: a tap starts a chat about the documents in one
/// (the Android app's `DocumentsScreen`)
struct DocumentsView: View {
    let pc: PCModel
    let ask: (Workspace) -> Void

    var body: some View {
        List {
            Group {
                if UIImagePickerController.isSourceTypeAvailable(.camera) {
                    Section { PhotographLetter(pc: pc) }
                }
                Section(quiet: "recent_documents") {
                    if let recent = pc.home?.recent {
                        if recent.isEmpty { Text("documents_none").foregroundStyle(Brand.quiet) }
                        ForEach(recent) { DocumentRow(document: $0, deadlines: pc.deadlines ?? [], full: true).accessibilityIdentifier("document") }
                    } else {
                        Text("documents_unread").foregroundStyle(Brand.quiet)
                    }
                }
                if let workspaces = pc.workspaces {
                    Section(quiet: "workspaces") {
                        if workspaces.isEmpty { Text("no_workspaces").foregroundStyle(Brand.quiet) }
                        ForEach(workspaces) { ws in
                            Button { ask(ws) } label: {
                                HStack {
                                    Label { Text(verbatim: L.workspaceName(ws.name)).foregroundStyle(Color.primary) } icon: { Image(systemName: "folder") }
                                    Spacer(minLength: 8)
                                    Image(systemName: "square.and.pencil").appFont(.footnote).foregroundStyle(Brand.quiet).accessibilityHidden(true)
                                }
                                .contentShape(.rect)
                            }
                            .accessibilityHint(Text("new_chat"))
                            .accessibilityIdentifier("workspace")
                        }
                    }
                }
            }
            .themedRows()
        }
        .labelStyle(RowLabelStyle())
        .refreshable { await pc.refresh() }
        .navigationTitle(Text("nav_documents"))
        .modifier(TitleSize())
        .safeAreaInset(edge: .bottom) { if pc.upload != nil { UploadCard(pc: pc).bottomBar() } }
        .modifier(NoticeAtBottom(pc: pc))
        .task { if !pc.workspacesRead { await pc.refresh() } }
    }
}
