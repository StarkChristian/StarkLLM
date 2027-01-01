import AVFoundation
import PhotosUI
import StarkCore
import SwiftUI

/// Scan the PC's QR code (or choose a picture of it), confirm the PC, pair.
struct PairingView: View {
    @Environment(\.appTheme) private var theme
    @State var model: PairingModel
    @State private var picked: PhotosPickerItem?
    @State private var camera = CameraAccess.now
    /// the camera has read nothing for a while: the page says what helps
    @State private var needsHelp = false
    @Environment(\.dismiss) private var dismiss
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.openURL) private var openURL
    @Environment(\.dynamicTypeSize) private var size
    var onPaired: () -> Void = {}
    @ScaledMetric(relativeTo: .largeTitle) private var check: CGFloat = 48
    @ScaledMetric(relativeTo: .largeTitle) private var digits: CGFloat = 44

    var body: some View {
        NavigationStack {
            // scrolls when large text does not fit (or in landscape), else in the middle
            GeometryReader { space in
                ScrollView {
                    content
                        .padding(24)
                        .frame(maxWidth: Layout.readableWidth)
                        .frame(maxWidth: .infinity, minHeight: space.size.height)
                }
                .scrollBounceBehavior(.basedOnSize)
                .modifier(ButtonShape())
                .themedScreen()
            }
                // the result is not "scan"; and beside its button it must not be cut
                .navigationTitle(Text(model.state == .idle ? "scan_button" : "pair_button"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(model.isPaired ? "close" : "cancel") { if model.isPairing { model.cancel() } else { dismiss() } }
                    }
                }
        }
        .interactiveDismissDisabled(model.isPairing)
        // the code stays readable, and the connection open, while somebody goes to the PC
        .onChange(of: model.isPairing) { _, waits in UIApplication.shared.isIdleTimerDisabled = waits }
        // however it was closed (swiped down, too): the app uses the PC that is paired now
        .onDisappear { if model.isPaired { onPaired() } }
        .task { await askForCamera() }
        #if DEBUG
        // test builds only: a device test passes the PC's pairing link instead of a camera scan (StarkPairURL)
        .task { if let text = UserDefaults.standard.string(forKey: "StarkPairURL"), !text.isEmpty { model.scanned(text) } }
        #endif
        // allowed meanwhile in Settings
        .onChange(of: scenePhase) { _, phase in if phase == .active { camera = .now } }
        .onChange(of: picked) { _, item in
            guard let item else { return }
            picked = nil
            Task { await read(item) }
        }
    }

    @ViewBuilder private var content: some View {
        switch model.state {
        case .idle:
            VStack(spacing: 16) {
                if camera == .allowed {
                    QRScannerView { model.scanned($0) }
                        .aspectRatio(1, contentMode: .fit)
                        .clipShape(RoundedRectangle(cornerRadius: 16))
                        .accessibilityLabel(Text("scan_hint"))
                        .task {
                            needsHelp = false
                            try? await Task.sleep(for: ScanCamera.help)
                            guard !Task.isCancelled else { return }
                            needsHelp = true
                            // nobody who cannot see the page would notice the new line
                            AccessibilityNotification.Announcement(String(localized: "scan_help_ios")).post()
                        }
                }
                if camera == .denied {
                    Text("camera_permission_needed").appFont(.callout).foregroundStyle(Brand.quiet).multilineTextAlignment(.center)
                    Button("open_settings") { if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) } }
                        .buttonStyle(.borderedProminent).tint(theme.fill)
                } else {
                    Text(camera == .allowed && needsHelp ? "scan_help_ios" : "scan_hint")
                        .appFont(.callout).foregroundStyle(Brand.quiet).multilineTextAlignment(.center)
                }
                PhotosPicker(selection: $picked, matching: .images) {
                    Label { Text("choose_qr_picture").foregroundStyle(Color.primary) } icon: { Image(systemName: "photo") }
                }
                .buttonStyle(.bordered)
                // the link the PC copies beside its QR code. The system's paste button: the app reads the clipboard only when
                // it is tapped (no question from iOS), and the text goes the way of a scanned code (parse, confirm, pair)
                VStack(spacing: 6) {
                    Text("paste_pairing_link").appFont(.callout).foregroundStyle(Brand.quiet).multilineTextAlignment(.center)
                    PasteButton(payloadType: String.self) { strings in
                        let text = strings.first ?? ""
                        Task { @MainActor in model.scanned(text) }
                    }
                    .labelStyle(.titleAndIcon)
                    .accessibilityIdentifier("paste_pairing_link")
                }
            }
        case .confirm(let info):
            VStack(alignment: .leading, spacing: 16) {
                Text(L.format("confirm_pair_title", info.pcName)).appFont(.title2, weight: .bold).accessibilityAddTraits(.isHeader)
                if size.isAccessibilitySize {
                    // an address is not broken in two: each has a line of its own
                    Text(L.withoutAddresses(String(localized: "confirm_pair_body")))
                    ForEach(info.addresses, id: \.self) {
                        Text(verbatim: $0).lineLimit(1).minimumScaleFactor(0.4).environment(\.layoutDirection, .leftToRight)
                    }
                } else {
                    Text(L.format("confirm_pair_body", L.addresses(info.addresses)))
                }
                // beside each other when both fit on one line
                ViewThatFits(in: .horizontal) {
                    HStack { confirmButtons.lineLimit(1) }
                    VStack(alignment: .leading) { confirmButtons }
                }
            }
        case .pairing(_, let match):
            VStack(spacing: 16) {
                Text("pair_allow_title_ios").appFont(.title2, weight: .bold).accessibilityAddTraits(.isHeader)
                Text("pair_allow_body_ios")
                Text(verbatim: "\(match.prefix(3)) \(match.suffix(3))")
                    .font(.system(size: digits, weight: .bold, design: .rounded)).monospacedDigit()
                    .lineLimit(1).minimumScaleFactor(0.4)
                    .environment(\.layoutDirection, .leftToRight)
                    .speechSpellsOutCharacters()
                    .accessibilityIdentifier("pair_code")
                ProgressView()
                Button("cancel", role: .cancel) { model.cancel() }.buttonStyle(.bordered)
            }
            .multilineTextAlignment(.center)
        case .paired(let name, let version):
            VStack(spacing: 12) {
                Image(systemName: "checkmark.circle.fill").font(.system(size: check)).foregroundStyle(.tint)
                    .accessibilityHidden(true)
                Text("connected").appFont(.title2, weight: .bold)
                Text(name).appFont(.headline).multilineTextAlignment(.center)
                if !version.isEmpty { Text(L.format("pc_version", version)).foregroundStyle(Brand.quiet).multilineTextAlignment(.center) }
                Button("close") { dismiss() }.buttonStyle(.borderedProminent).tint(theme.fill)
            }
        case .failed(let message):
            VStack(spacing: 16) {
                Text(message).multilineTextAlignment(.center)
                Button("scan_button") { model.cancel() }.buttonStyle(.borderedProminent).tint(theme.fill)
            }
        }
    }

    @ViewBuilder private var confirmButtons: some View {
        Button("cancel", role: .cancel) { model.cancel() }.buttonStyle(.bordered)
        Button("pair_button") { Task { await model.confirm() } }.buttonStyle(.borderedProminent).tint(theme.fill)
    }

    /// iOS asks the first time; after a "no" the screen says where it can be allowed
    private func askForCamera() async {
        guard camera == .ask else { return }
        _ = await AVCaptureDevice.requestAccess(for: .video)
        camera = .now
    }

    private func read(_ item: PhotosPickerItem) async {
        guard let data = try? await item.loadTransferable(type: Data.self), let image = QRCode.picture(data),
              let texts = try? QRCode.texts(in: image) else {
            model.scanned("")
            return
        }
        // a screenshot may show other codes too
        model.scanned(texts.first { PairingInfo.parse($0) != nil } ?? "")
    }
}
