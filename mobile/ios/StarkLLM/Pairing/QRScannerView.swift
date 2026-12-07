import AVFoundation
import SwiftUI

/// The live camera, reading QR codes (AVFoundation). The camera starts only when this view is shown after a tap, and
/// stops when it goes away; nothing is recorded. The Simulator has no camera: there a picture of the code is chosen.
struct QRScannerView: UIViewControllerRepresentable {
    let onText: (String) -> Void

    func makeUIViewController(context: Context) -> ScannerController {
        let controller = ScannerController()
        controller.onText = onText
        return controller
    }

    func updateUIViewController(_ controller: ScannerController, context: Context) {}

}

/// Whether the camera can be used
enum CameraAccess: Equatable {
    /// `none`: there is no camera (the Simulator); `ask`: iOS has not asked the user yet
    case none, ask, allowed, denied

    static var now: CameraAccess {
        of(AVCaptureDevice.authorizationStatus(for: .video), hasCamera: AVCaptureDevice.default(for: .video) != nil)
    }

    static func of(_ status: AVAuthorizationStatus, hasCamera: Bool) -> CameraAccess {
        switch status {
        case .denied, .restricted: .denied
        case _ where !hasCamera: .none
        case .authorized: .allowed
        default: .ask
        }
    }
}

final class ScannerController: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
    var onText: ((String) -> Void)?
    private let session = AVCaptureSession()
    private var preview: AVCaptureVideoPreviewLayer?

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        guard let device = AVCaptureDevice.default(for: .video), let input = try? AVCaptureDeviceInput(device: device),
              session.canAddInput(input) else { return }
        session.addInput(input)
        let output = AVCaptureMetadataOutput()
        guard session.canAddOutput(output) else { return }
        session.addOutput(output)
        output.setMetadataObjectsDelegate(self, queue: .main)
        output.metadataObjectTypes = [.qr]
        let layer = AVCaptureVideoPreviewLayer(session: session)
        layer.videoGravity = .resizeAspectFill
        view.layer.addSublayer(layer)
        preview = layer
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        preview?.frame = view.bounds
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        let session = self.session
        DispatchQueue.global(qos: .userInitiated).async { session.startRunning() }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        session.stopRunning()
    }

    nonisolated func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject],
                                    from connection: AVCaptureConnection) {
        let text = objects.compactMap { ($0 as? AVMetadataMachineReadableCodeObject)?.stringValue }.first
        guard let text else { return }
        MainActor.assumeIsolated { onText?(text) }
    }
}
