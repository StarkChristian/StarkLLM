import SwiftUI

/// "Privacy" (the Android app's PrivacyScreen): how private StarkLLM on the PC is now, what that means, and the one switch
/// this device has. It can only make the PC more private; the way back is on the PC.
struct PrivacyView: View {
    @Bindable var pc: PCModel
    var check: PersonCheck = DeviceOwnerCheck()
    @State private var confirmOffline = false

    /// The PC's strictest mode, "Confidential", is not listed: no phone reaches a PC in it, so this device cannot know of it
    enum Mode: CaseIterable { case connected, offline }

    /// nil: the PC has not answered, so it is not known
    static func mode(_ pc: PCModel) -> Mode? { pc.pcOffline ? .offline : pc.hello != nil ? .connected : nil }

    var body: some View {
        let now = Self.mode(pc)
        List {
            Group {
                NoticeRow(pc: pc)
                Section {
                    row(.connected, "connected", "mode_connected_hint_ios", now: now)
                    row(.offline, "mode_offline", "mode_offline_hint_ios", now: now)
                } header: {
                    Text("privacy_intro").appFont(.subheadline).foregroundStyle(Brand.quiet).textCase(nil).padding(.bottom, 6)
                }
                Section {
                    Label("privacy_switch_note_ios", systemImage: "lock.shield")
                    if pc.canManage, now == .connected {
                        Button { confirmOffline = true } label: {
                            HStack {
                                Label("action_offline", systemImage: "wifi.slash")
                                if pc.actionRunning == "go-offline" { Spacer(); ProgressView() }
                            }
                        }
                        .disabled(pc.actionRunning != nil)
                        .accessibilityIdentifier("privacy_offline")
                    }
                } footer: {
                    VStack(alignment: .leading, spacing: 12) {
                        // before the PC answered it is not known what this device may do
                        if pc.hello != nil, !pc.canManage { QuietText("actions_not_allowed_ios") }
                        QuietText("privacy_note_ios")
                        QuietText("privacy_kept_ios")
                    }
                }
            }
            .themedRows()
        }
        .labelStyle(RowLabelStyle())
        .refreshable { await pc.refreshPC() }
        .navigationTitle(Text("nav_privacy"))
        .modifier(TitleSize())
        .modifier(NoticeAtBottom(pc: pc))
        .onAppear { Task { await pc.refreshPC() } }
        .modifier(OfflineQuestion(shown: $confirmOffline) { Task { await pc.runAction("go-offline", check: check) } })
    }

    private func row(_ mode: Mode, _ title: LocalizedStringKey, _ hint: LocalizedStringKey, now: Mode?) -> some View {
        Label {
            VStack(alignment: .leading, spacing: 3) {
                Text(title).appFont(.headline)
                if mode == now { Text("mode_now").appFont(.footnote, weight: .semibold).foregroundStyle(.tint) }
                Text(hint).appFont(.footnote).foregroundStyle(Brand.quiet)
            }
        } icon: {
            // not round marks: they would look as if a tap chose the mode
            Image(systemName: mode == .connected ? "wifi" : "wifi.slash").opacity(mode == now ? 1 : 0.5)
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(mode == now ? .isSelected : [])
    }
}

/// "Switch fully offline" is asked first, on both pages that offer it
struct OfflineQuestion: ViewModifier {
    @Binding var shown: Bool
    let go: () -> Void

    func body(content: Content) -> some View {
        content.alert("action_offline", isPresented: $shown) {
            Button("action_offline_go", role: .destructive, action: go)
            Button("cancel", role: .cancel) {}
        } message: {
            Text("action_offline_confirm_ios")
        }
    }
}
