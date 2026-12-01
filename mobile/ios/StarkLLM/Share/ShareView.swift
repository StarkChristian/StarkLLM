import StarkCore
import SwiftUI

/// What the share sheet shows (ShareModel)
struct ShareView: View {
    @Bindable var model: ShareModel
    let close: () -> Void

    var body: some View {
        NavigationStack {
            Form {
                switch model.state {
                case .starting:
                    ProgressView().frame(maxWidth: .infinity)
                case .locked:
                    Text("lock_title")
                    Button("unlock", systemImage: "lock.open") { Task { await model.start() } }
                case .refused(let text):
                    Text(verbatim: text)
                case .choosing:
                    Section {
                        Label(L.fileName(model.fileName), systemImage: "doc").lineLimit(2)
                        Label(model.pcName, systemImage: "desktopcomputer")
                    }
                    Picker("workspaces", selection: Binding(get: { model.workspace?.id ?? 0 }, set: { model.workspaceID = $0 })) {
                        ForEach(model.workspaces) { Text(verbatim: $0.name).tag($0.id) }
                    }
                    .pickerStyle(.inline)
                case .sending(let part):
                    Text("uploading")
                    ProgressView(value: part)
                case .sent(let text):
                    Label(text, systemImage: "checkmark.circle")
                case .failed(let text):
                    Label(text, systemImage: "exclamationmark.circle")
                }
            }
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
    }

    private var ended: Bool {
        switch model.state {
        case .sent, .failed, .refused: true
        default: false
        }
    }
}
