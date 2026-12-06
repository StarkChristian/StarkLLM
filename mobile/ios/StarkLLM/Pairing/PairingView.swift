import PhotosUI
import StarkCore
import SwiftUI

/// Scan the PC's QR code (or choose a picture of it), confirm the PC, pair.
struct PairingView: View {
    @State var model: PairingModel
    @State private var picked: PhotosPickerItem?
    @Environment(\.dismiss) private var dismiss
    var onPaired: () -> Void = {}
    @ScaledMetric(relativeTo: .largeTitle) private var check: CGFloat = 48

    var body: some View {
        NavigationStack {
            content
                .padding(24)
                .frame(maxWidth: Layout.readableWidth)
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .navigationTitle(Text("scan_button"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("cancel") { dismiss() }
                    }
                }
        }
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
                if QRScannerView.isAvailable {
                    QRScannerView { model.scanned($0) }
                        .aspectRatio(1, contentMode: .fit)
                        .clipShape(RoundedRectangle(cornerRadius: 16))
                        .accessibilityLabel(Text("scan_hint"))
                }
                Text("scan_hint").font(.callout).foregroundStyle(.secondary)
                PhotosPicker(selection: $picked, matching: .images) {
                    Label("choose_qr_picture", systemImage: "photo")
                }
                .buttonStyle(.bordered)
            }
        case .confirm(let info):
            VStack(alignment: .leading, spacing: 16) {
                Text(L.format("confirm_pair_title", info.pcName)).font(.title2.bold()).accessibilityAddTraits(.isHeader)
                Text(L.format("confirm_pair_body", info.addresses.joined(separator: ", ")))
                HStack {
                    Button("cancel", role: .cancel) { model.cancel() }.buttonStyle(.bordered)
                    Button("pair_button") { Task { await model.confirm() } }.buttonStyle(.borderedProminent)
                }
            }
        case .pairing:
            ProgressView { Text("pairing_progress") }
        case .paired(let name, let version):
            VStack(spacing: 12) {
                Image(systemName: "checkmark.circle.fill").font(.system(size: check)).foregroundStyle(Brand.violet)
                    .accessibilityHidden(true)
                Text("connected").font(.title2.bold())
                Text(name).font(.headline)
                if !version.isEmpty { Text(L.format("pc_version", version)).foregroundStyle(.secondary) }
                Button("close") { onPaired(); dismiss() }.buttonStyle(.borderedProminent)
            }
        case .failed(let message):
            VStack(spacing: 16) {
                Text(message).multilineTextAlignment(.center)
                Button("scan_button") { model.cancel() }.buttonStyle(.borderedProminent)
            }
        }
    }

    private func read(_ item: PhotosPickerItem) async {
        guard let data = try? await item.loadTransferable(type: Data.self), let image = UIImage(data: data)?.cgImage,
              let text = try? QRCode.texts(in: image).first else {
            model.scanned("")
            return
        }
        model.scanned(text)
    }
}
