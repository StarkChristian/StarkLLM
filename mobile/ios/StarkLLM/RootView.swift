import SwiftUI

/// The app shell: the four main places of the Android app's drawer as tabs. The screens come in later pull requests;
/// until a PC is paired, Home shows how to pair.
struct RootView: View {
    let store: LinkStore
    @State private var current: PairedPC?

    init(store: LinkStore = .live()) {
        self.store = store
        _current = State(initialValue: store.current)
    }

    var body: some View {
        TabView {
            NavigationStack {
                if let current {
                    ConnectedView(pc: current) { try? store.remove(current.id); self.current = store.current }
                } else {
                    PairIntroView(store: store) { current = store.current }
                }
            }
                .tabItem { Label("nav_home", systemImage: "house") }
            NavigationStack { Placeholder(title: "nav_deadlines") }
                .tabItem { Label("nav_deadlines", systemImage: "calendar") }
            NavigationStack { Placeholder(title: "nav_this_pc") }
                .tabItem { Label("nav_this_pc", systemImage: "desktopcomputer") }
            NavigationStack { Placeholder(title: "nav_settings") }
                .tabItem { Label("nav_settings", systemImage: "gearshape") }
        }
    }
}

/// How to pair (the Android app's pairing screen, `ui/Pairing.kt`); the scan button comes with the protocol client.
/// On an iPad (or any wide window) the text keeps a readable width in the middle instead of running across the screen.
struct PairIntroView: View {
    let store: LinkStore
    var onPaired: () -> Void = {}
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
                    .font(.largeTitle.bold())
                    .accessibilityAddTraits(.isHeader)
                Text("pair_subtitle")
                    .font(.title3)
                    .foregroundStyle(.secondary)
                VStack(alignment: .leading, spacing: 14) {
                    Step(number: 1, text: "pair_step1")
                    Step(number: 2, text: "pair_step2")
                    Step(number: 3, text: "pair_step3")
                }
                Button {
                    pairing = true
                } label: {
                    Label("scan_button", systemImage: "qrcode.viewfinder").frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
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

/// A PC is paired: its name, and unpairing (the screens of the PC come in later pull requests)
struct ConnectedView: View {
    let pc: PairedPC
    var onUnpair: () -> Void
    @State private var confirmUnpair = false

    var body: some View {
        List {
            Section {
                Label(pc.pcName, systemImage: "desktopcomputer")
            } header: {
                Text("connected")
            }
            Section {
                Button("unpair", role: .destructive) { confirmUnpair = true }
            }
        }
        .navigationTitle(Text("nav_home"))
        .confirmationDialog(Text("unpair"), isPresented: $confirmUnpair, titleVisibility: .visible) {
            Button("unpair", role: .destructive, action: onUnpair)
        } message: {
            Text("unpair_confirm")
        }
    }
}

enum Layout {
    /// the widest a column of text gets (about 70 characters at the body size), on iPad and in landscape
    static let readableWidth: CGFloat = 640
}

private struct Step: View {
    let number: Int
    let text: LocalizedStringKey

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(number, format: .number)
                .font(.headline)
                .foregroundStyle(.white)
                .frame(minWidth: 28, minHeight: 28)
                .background(Circle().fill(Brand.violet))
                .accessibilityHidden(true)
            Text(text)
                .fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityElement(children: .combine)
    }
}

private struct Placeholder: View {
    let title: LocalizedStringKey

    var body: some View {
        Brand.logo
            .resizable()
            .scaledToFit()
            .frame(width: 64, height: 64)
            .opacity(0.4)
            .accessibilityHidden(true)
            .navigationTitle(title)
    }
}

#Preview {
    RootView(store: LinkStore(directory: FileManager.default.temporaryDirectory, vault: MemoryVault()))
}
