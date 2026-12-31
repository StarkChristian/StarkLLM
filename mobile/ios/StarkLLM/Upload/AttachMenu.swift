import AVFoundation
import PhotosUI
import StarkCore
import SwiftUI

/// "+" next to the question field: a photo, a picture of the library or a file into the workspace
struct AttachMenu: View {
    @Bindable var pc: PCModel
    let workspace: Workspace?
    /// what is attached goes with the next question of this chat
    var chat: ChatModel?
    @State private var attach = Attach()
    // not private: a private property would make the memberwise initializer private on older compilers
    var scale = BarScale()

    var body: some View {
        Menu {
            Section {
                if UIImagePickerController.isSourceTypeAvailable(.camera) {
                    Button("attach_camera", systemImage: "camera") { Attach.openCamera($attach) }
                }
                Button("attach_photos", systemImage: "photo") { attach.photos = true }
                Button("attach_files", systemImage: "doc") { attach.files = true }
            } header: {
                Text(pc.canSend ? L.format("attach_hint", L.workspaceName(workspace?.name ?? "")) : PairingModel.text(for: .notAllowed))
            }
            .disabled(!pc.canSend || workspace == nil || pc.upload?.isSending == true)
        } label: {
            Image(systemName: "plus").font(.system(size: 17 * scale.value, weight: .semibold))
                .frame(width: 44 * scale.value, height: 44 * scale.value).contentShape(.rect)
        }
        .accessibilityLabel(Text("attach"))
        .accessibilityShowsLargeContentViewer { Image(systemName: "plus"); Text("attach") }
        .modifier(AttachSheets(pc: pc, workspace: workspace, chat: chat, attach: $attach))
    }
}

/// "Photograph a letter" on Home
struct PhotographLetter: View {
    @Bindable var pc: PCModel
    @State private var attach = Attach()

    var body: some View {
        Button { Attach.openCamera($attach) } label: {
            Label {
                VStack(alignment: .leading) {
                    Text("home_photo").foregroundStyle(Color.primary)
                    if let ws = pc.workspace {
                        Text(L.format("home_photo_hint", L.workspaceName(ws.name))).appFont(.footnote).foregroundStyle(Brand.quiet)
                    }
                }
            } icon: {
                Image(systemName: "camera")
            }
        }
        .disabled(!pc.canSend || pc.workspace == nil || pc.upload?.isSending == true)
        .modifier(AttachSheets(pc: pc, workspace: pc.workspace, attach: $attach))
    }
}

/// what is open
struct Attach {
    var camera = false
    var cameraDenied = false
    var photos = false
    var files = false

    /// the first time iOS asks; after a "no" the camera would only be black
    static func openCamera(_ attach: Binding<Attach>) {
        switch CameraAccess.now {
        case .none, .denied: attach.wrappedValue.cameraDenied = true
        case .allowed: attach.wrappedValue.camera = true
        case .ask:
            Task {
                let allowed = await AVCaptureDevice.requestAccess(for: .video)
                if allowed { attach.wrappedValue.camera = true } else { attach.wrappedValue.cameraDenied = true }
            }
        }
    }
}

private struct AttachSheets: ViewModifier {
    let pc: PCModel
    let workspace: Workspace?
    var chat: ChatModel?
    @Binding var attach: Attach
    @State private var picked: PhotosPickerItem?
    @Environment(\.openURL) private var openURL

    func body(content: Content) -> some View {
        content
            .fullScreenCover(isPresented: $attach.camera) {
                CameraPicker { image in
                    attach.camera = false
                    if let image { send { try UploadFile.from(image: image) } }
                }
                .ignoresSafeArea()
            }
            .photosPicker(isPresented: $attach.photos, selection: $picked, matching: .images, preferredItemEncoding: .compatible)
            .onChange(of: picked) { _, item in
                guard let item else { return }
                picked = nil
                Task {
                    let data = try? await item.loadTransferable(type: Data.self)
                    send {
                        guard let data else { throw UploadFile.Refused.unreadable }
                        return try UploadFile.from(imageData: data)
                    }
                }
            }
            .fileImporter(isPresented: $attach.files, allowedContentTypes: UploadFile.types) { result in
                if case .success(let url) = result { send { try UploadFile.from(url) } }
            }
            .alert("permission_title", isPresented: $attach.cameraDenied) {
                Button("open_settings") { if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) } }
                Button("cancel", role: .cancel) {}
            } message: {
                Text("camera_permission_needed")
            }
    }

    /// the copy is made off the main thread: a file of 100 MB or an iCloud file takes its time
    private func send(_ make: @escaping @Sendable () throws -> UploadFile) {
        guard let workspace else { return }
        Task {
            let result = await Task.detached { Result { try make() } }.value
            switch result {
            case .success(let file): pc.send(file, to: workspace, for: chat)
            case .failure(let error):
                pc.upload?.cancel()
                pc.upload = UploadModel(refused: .of(error), workspace: workspace)
            }
        }
    }
}

/// The system's camera; the photo goes to the PC and never into the library
private struct CameraPicker: UIViewControllerRepresentable {
    let done: (UIImage?) -> Void

    func makeUIViewController(context: Context) -> UIImagePickerController {
        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.delegate = context.coordinator
        return picker
    }

    func updateUIViewController(_ controller: UIImagePickerController, context: Context) {}

    func makeCoordinator() -> Coordinator { Coordinator(done: done) }

    @MainActor final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let done: (UIImage?) -> Void
        init(done: @escaping (UIImage?) -> Void) { self.done = done }

        func imagePickerController(_ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            done(info[.originalImage] as? UIImage)
        }

        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { done(nil) }
    }
}

/// The upload above the question field: progress with Cancel, then what the PC says
struct UploadCard: View {
    @Bindable var pc: PCModel

    var body: some View {
        if let upload = pc.upload {
            HStack(spacing: 10) {
                VStack(alignment: .leading, spacing: 4) {
                    VStack(alignment: .leading, spacing: 4) {
                        if !upload.name.isEmpty { Text(verbatim: L.fileName(upload.name)).appFont(.footnote, weight: .bold).lineLimit(1) }
                        Text(text(upload)).appFont(.footnote).fixedSize(horizontal: false, vertical: true)
                        switch upload.phase {
                        case .sending(let part): ProgressView(value: part)
                        case .reading: ProgressView().controlSize(.small)
                        default: EmptyView()
                        }
                    }
                    .accessibilityElement(children: .combine)
                    if cut(upload) {
                        Button("queue_send_again") { upload.sendAgain(pc: pc) }
                            .appFont(.footnote, weight: .bold)
                            .frame(minHeight: 44)
                    }
                }
                Spacer(minLength: 0)
                Button {
                    upload.cancel()
                    pc.upload = nil
                } label: {
                    Image(systemName: "xmark").frame(width: 44, height: 44)
                }
                .tint(Brand.quiet)
                .accessibilityLabel(Text(upload.isSending ? "cancel" : "close"))
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 6)
            .background(failed(upload) ? AnyShapeStyle(Color.red.opacity(0.12)) : AnyShapeStyle(.themeCard), in: .rect(cornerRadius: 12))
        }
    }

    /// a PC that is back is not called unreachable any more
    private func text(_ upload: UploadModel) -> String {
        cut(upload) && pc.hello?.signedIn == true ? String(localized: "upload_cut") : upload.text
    }

    private func cut(_ upload: UploadModel) -> Bool { if case .cut = upload.phase { true } else { false } }

    private func failed(_ upload: UploadModel) -> Bool { if case .failed = upload.phase { true } else { cut(upload) } }
}
