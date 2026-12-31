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

/// How the camera is set to read a code on a computer's screen: near, bright, and often in a dark window
enum ScanCamera {
    /// the side of the code on the screen, in millimetres (a small one)
    static let code = 50.0
    /// the part of the picture's width that the code should fill
    static let fill = 0.5
    static let zooms = 1.5...2.0
    /// without a code for so long the page says what helps, as on Android
    static let help = Duration.seconds(10)
    /// the usual exposure gets this long before darker ones are tried
    static let patience = 3

    /// People come close until the code is large in the picture; nearer than the lens can focus (15 to 25 cm) it is only a
    /// blur. The zoom makes the code that large from where the lens is sharp.
    /// `nearest`: the lens's shortest distance in millimetres, -1 when it is not known. `view`: the angle of the picture's
    /// long side in degrees. `ratio`: its short side by its long side (the page shows the whole short side).
    static func zoom(nearest: Int, view: Float, ratio: Double, most: CGFloat) -> CGFloat {
        var zoom = zooms.lowerBound
        if nearest > 0, view > 0, view < 180, ratio > 0 {
            let width = 2 * tan(Double(view) / 2 * .pi / 180) * ratio      // of the picture, one millimetre away
            let distance = code / fill / width                             // where the code fills its part without a zoom
            zoom = min(max(Double(nearest) / distance, zooms.lowerBound), zooms.upperBound)
        }
        return max(1, min(CGFloat(zoom), most))
    }

    /// A white code in a dark window comes out too bright, and its white runs into the black squares. While nothing is read
    /// the exposure steps 0, -1, -2, -3 EV, one step a second (Android's `exposureSteps`), as far as the camera goes.
    static func bias(second: Int, least: Float) -> Float {
        guard second >= patience else { return 0 }
        return max(-Float((second - patience + 1) % 4), min(least, 0))
    }
}

final class ScannerController: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
    var onText: ((String) -> Void)?
    private let session = AVCaptureSession()
    /// starting and stopping one after the other: a page closed at once must not leave the camera running
    private let queue = DispatchQueue(label: "scanner")
    private var device: AVCaptureDevice?
    private var steps: Task<Void, Never>?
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
        // read in the whole picture (`rectOfInterest` stays as it is): also a code at the edge
        output.metadataObjectTypes = [.qr]
        self.device = device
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
        guard let device else { return }
        queue.async { [session] in
            session.startRunning()
            // after the start: the session chooses the camera's format, and a new format resets these
            Self.setUp(device)
        }
        steps?.cancel()
        steps = Task { [queue] in
            for second in 1... {
                try? await Task.sleep(for: .seconds(1))
                if Task.isCancelled { return }
                queue.async { Self.expose(device, second: second) }
            }
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        steps?.cancel()
        queue.async { [session] in session.stopRunning() }
    }

    /// sharp and rightly exposed in the middle, where the code is held, and near
    private nonisolated static func setUp(_ device: AVCaptureDevice) {
        guard (try? device.lockForConfiguration()) != nil else { return }
        defer { device.unlockForConfiguration() }
        let middle = CGPoint(x: 0.5, y: 0.5)
        if device.isAutoFocusRangeRestrictionSupported { device.autoFocusRangeRestriction = .near }
        if device.isFocusPointOfInterestSupported { device.focusPointOfInterest = middle }
        if device.isFocusModeSupported(.continuousAutoFocus) { device.focusMode = .continuousAutoFocus }
        if device.isExposurePointOfInterestSupported { device.exposurePointOfInterest = middle }
        if device.isExposureModeSupported(.continuousAutoExposure) { device.exposureMode = .continuousAutoExposure }
        // one from the last time would still count
        device.setExposureTargetBias(0)
        let format = device.activeFormat, size = CMVideoFormatDescriptionGetDimensions(format.formatDescription)
        let zoom = ScanCamera.zoom(nearest: device.minimumFocusDistance, view: format.videoFieldOfView,
                                   ratio: size.width > 0 ? Double(size.height) / Double(size.width) : 0,
                                   most: device.maxAvailableVideoZoomFactor)
        device.videoZoomFactor = max(zoom, device.minAvailableVideoZoomFactor)
    }

    private nonisolated static func expose(_ device: AVCaptureDevice, second: Int) {
        let bias = ScanCamera.bias(second: second, least: device.minExposureTargetBias)
        guard bias != device.exposureTargetBias, (try? device.lockForConfiguration()) != nil else { return }
        defer { device.unlockForConfiguration() }
        device.setExposureTargetBias(bias)
    }

    nonisolated func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject],
                                    from connection: AVCaptureConnection) {
        let text = objects.compactMap { ($0 as? AVMetadataMachineReadableCodeObject)?.stringValue }.first
        guard let text else { return }
        MainActor.assumeIsolated { onText?(text) }
    }
}
