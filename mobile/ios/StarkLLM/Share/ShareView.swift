import StarkCore
import SwiftUI

/// What the share sheet shows (ShareModel)
struct ShareView: View {
    @Bindable var model: ShareModel
    let close: () -> Void

    var body: some View {
        NavigationStack {
            Form {
                Group {
                    switch model.state {
                    case .starting:
                        ProgressView().frame(maxWidth: .infinity)
                    case .locked:
                        Text("lock_title")
                        Button("unlock", systemImage: "lock.open") { Task { await model.start() } }
                    case .refused(let text):
                        Text(verbatim: text)
                    case .passage(let text):
                        Section { Text(verbatim: text).lineLimit(6) }
                        Section {
                            Button("share_ask_ios", systemImage: "bubble.left") { model.ask() }.accessibilityIdentifier("share_ask")
                            Button("share_as_document_ios", systemImage: "doc") { Task { await model.asDocument() } }
                        }
                    case .choosing:
                        Section {
                            Label(L.fileName(model.fileName), systemImage: "doc").lineLimit(2)
                            Label { Text(verbatim: model.pcName) } icon: { Brand.lucyIcon() }
                        }
                        Section(quiet: "workspaces") {
                            Picker("workspaces", selection: Binding(get: { model.workspace?.id ?? 0 }, set: { model.workspaceID = $0 })) {
                                ForEach(model.workspaces) { Text(verbatim: L.workspaceName($0.name)).tag($0.id) }
                            }
                            .pickerStyle(.inline)
                            .labelsHidden()
                        }
                    case .sending(let part):
                        Text("uploading")
                        ProgressView(value: part)
                    case .sent(let text), .kept(let text):
                        Label(text, systemImage: "checkmark.circle")
                    case .failed(let text):
                        Label(text, systemImage: "exclamationmark.circle")
                    }
                }
                .themedRows()
            }
            .themedScreen()
            .labelStyle(RowLabelStyle())
            .navigationTitle(Text(verbatim: "StarkLLM"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(ended ? "close" : "cancel", action: close) }
                if model.state == .choosing {
                    ToolbarItem(placement: .confirmationAction) { Button("send") { model.send() } }
                }
            }
        }
        .task { await model.start() }
        // VoiceOver does not notice that the form changed
        .onChange(of: model.state) { _, state in
            if let text = Self.announcement(state) { AccessibilityNotification.Announcement(text).post() }
        }
    }

    /// how it ended, and that it is being sent
    static func announcement(_ state: ShareModel.State) -> String? {
        switch state {
        case .sent(let text), .kept(let text), .failed(let text), .refused(let text): text.isEmpty ? nil : text
        case .sending(let part): part == 0 ? String(localized: "uploading") : nil
        case .starting, .locked, .passage, .choosing: nil
        }
    }

    private var ended: Bool {
        switch model.state {
        case .sent, .kept, .failed, .refused: true
        default: false
        }
    }
}
