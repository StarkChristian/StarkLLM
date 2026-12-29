import StarkCore
import SwiftUI

/// "This PC" (the Android app's ThisPcScreen): what the paired PC says about itself, what this device may do, the two
/// actions, and the paired PCs
struct ThisPCView: View {
    @Bindable var pc: PCModel
    let pcs: [PairedPC]
    var check: PersonCheck = DeviceOwnerCheck()
    let select: (PairedPC) -> Void
    let add: () -> Void
    let unpair: () -> Void
    let privacy: () -> Void
    @State private var confirmOffline = false
    @State private var confirmUnpair = false

    var body: some View {
        List {
            Group {
                NoticeRow(pc: pc, shown: noticeShown)
                Section {
                    VStack(alignment: .leading, spacing: 3) {
                        Text(verbatim: pc.pc.pcName).appFont(.headline)
                        Text(pc.connectionText).appFont(.footnote).foregroundStyle(Brand.quiet)
                        if let version = [pc.status?.version, pc.hello?.version].compactMap({ $0 }).first(where: { !$0.isEmpty }) {
                            Text(L.format("pc_version", version)).appFont(.footnote).foregroundStyle(Brand.quiet)
                        }
                    }
                    .accessibilityElement(children: .combine)
                    // the privacy switch on the PC is not on "Connected": said plainly, not only as a passing notice
                    if pc.pcOffline {
                        Label {
                            Text("pc_offline_detail_ios").fixedSize(horizontal: false, vertical: true)
                        } icon: {
                            Image(systemName: "wifi.slash").foregroundStyle(Brand.violet)
                        }
                    }
                    if pc.otherDevice {
                        Label {
                            Text(verbatim: PairingModel.text(for: .wrongPC)).fixedSize(horizontal: false, vertical: true)
                        } icon: {
                            Image(systemName: "exclamationmark.triangle").foregroundStyle(Brand.violet)
                        }
                        .accessibilityIdentifier("pc_other_device")
                        Button("pair_button", systemImage: "qrcode.viewfinder", action: add).accessibilityIdentifier("pc_pair_again")
                    }
                }
                Section {
                    row("ai_model", Self.model(pc.engine, loading: pc.busy)) { Brand.lucyIcon() }
                    if let b = pc.status?.backup { row("backup", Self.backup(b), image: "externaldrive") }
                    if let p = pc.status?.protection {
                        row("protection", String(localized: p.enabled ? "protection_on" : "protection_off"), image: "lock.shield")
                    }
                    row("this_device_may_ios", Self.level(pc.hello?.level), image: "hand.raised")
                }
                Section {
                    Button(action: privacy) {
                        HStack {
                            Label {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text("nav_privacy").foregroundStyle(Color.primary)
                                    Text("privacy_open_hint").appFont(.footnote).foregroundStyle(Brand.quiet)
                                }
                            } icon: {
                                Image(systemName: "lock.shield")
                            }
                            Spacer(minLength: 8)
                            Image(systemName: "chevron.forward").appFont(.footnote).foregroundStyle(Brand.quiet).accessibilityHidden(true)
                        }
                        .contentShape(.rect)
                    }
                    .accessibilityIdentifier("pc_privacy")
                }
                // nothing reaches a PC that is fully offline: no actions offered
                if !pc.pcOffline { actions }
                Section(quiet: "paired_pcs") {
                    ForEach(pcs) { p in
                        Button { if p.id != pc.pc.id { select(p) } } label: {
                            HStack {
                                VStack(alignment: .leading) {
                                    Text(verbatim: p.pcName).foregroundStyle(Color.primary)
                                    if let address = p.addresses.first {
                                        Text(verbatim: address).appFont(.footnote).foregroundStyle(Brand.quiet)
                                    }
                                }
                                Spacer()
                                if p.id == pc.pc.id { Image(systemName: "checkmark").accessibilityHidden(true) }
                            }
                        }
                        .accessibilityAddTraits(p.id == pc.pc.id ? .isSelected : [])
                    }
                    Button("add_pc", systemImage: "plus", action: add)
                }
                Section {
                    Button(role: .destructive) { confirmUnpair = true } label: { Text("unpair_ios").foregroundStyle(Brand.red) }
                }
            }
            .themedRows()
        }
        .labelStyle(RowLabelStyle())
        .refreshable { await pc.refreshPC() }
        .navigationTitle(Text("nav_this_pc"))
        .modifier(TitleSize())
        .modifier(NoticeAtBottom(pc: pc, shown: noticeShown))
        .onAppear { Task { await pc.refreshPC() } }
        .modifier(OfflineQuestion(shown: $confirmOffline) { confirmed("go-offline") })
        .confirmationDialog(Text("unpair_ios"), isPresented: $confirmUnpair, titleVisibility: .visible) {
            Button("unpair_ios", role: .destructive, action: unpair)
        } message: {
            Text("unpair_confirm_ios")
        }
    }

    /// the row about the PC says it already
    private var noticeShown: Bool {
        !(pc.pcOffline && pc.notice == PairingModel.text(for: .pcOffline))
            && !(pc.otherDevice && pc.notice == PairingModel.text(for: .wrongPC))
    }

    /// Face ID, Touch ID or the passcode first
    private var actions: some View {
        Section {
            if pc.canManage {
                action("action_backup", name: "backup-now", image: "externaldrive.badge.checkmark") { confirmed("backup-now") }
                action("action_offline", name: "go-offline", image: "wifi.slash") { confirmOffline = true }
            }
        } header: {
            QuietText("actions")
        } footer: {
            if !pc.canManage { QuietText("actions_not_allowed_ios") }
        }
    }

    private func confirmed(_ name: String) {
        Task { await pc.runAction(name, check: check) }
    }

    private func row(_ title: LocalizedStringKey, _ value: String, image: String) -> some View {
        row(title, value) { Image(systemName: image) }
    }

    private func row(_ title: LocalizedStringKey, _ value: String, @ViewBuilder icon: () -> some View) -> some View {
        Label {
            VStack(alignment: .leading, spacing: 2) {
                Text(title).appFont(.footnote).foregroundStyle(Brand.quiet)
                Text(verbatim: value)
            }
        } icon: {
            icon()
        }
        .accessibilityElement(children: .combine)
    }

    private func action(_ title: LocalizedStringKey, name: String, image: String, run: @escaping () -> Void) -> some View {
        Button(action: run) {
            HStack {
                Label(title, systemImage: image)
                if pc.actionRunning == name {
                    Spacer()
                    ProgressView()
                }
            }
        }
        .disabled(pc.actionRunning != nil)
    }

    // MARK: texts

    static func model(_ engine: EngineStatus?, loading: Bool) -> String {
        guard let m = engine?.textModel else { return loading ? String(localized: "loading") : "–" }
        let state: String? = switch m.status {
        case "online": String(localized: "status_ready")
        case "unknown": nil
        default: String(localized: "status_not_ready")
        }
        return L.line([m.name.map(Bidi.isolated), state].compactMap { $0 }.joined(separator: " · "))
    }

    static func backup(_ b: PCStatus.Backup, now: Date = Date()) -> String {
        guard b.enabled else { return String(localized: "backup_off") }
        func relative(_ ms: Double) -> String {
            RelativeDateTimeFormatter().localizedString(for: Date(timeIntervalSince1970: ms / 1000), relativeTo: now)
        }
        let parts = [b.lastSuccess.map { L.format("backup_last", relative($0)) }, b.nextDue.map { L.format("backup_next", relative($0)) },
                     b.failed ? String(localized: "backup_error") : nil].compactMap { $0 }
        return parts.isEmpty ? String(localized: "backup_on") : parts.joined(separator: " · ")
    }

    static func level(_ level: String?) -> String {
        switch level {
        case "ask": String(localized: "level_ask")
        case "manage": String(localized: "level_manage")
        case nil: "–"
        default: String(localized: "level_work")
        }
    }
}
