import CoreImage
import CoreImage.CIFilterBuiltins

/// QR codes as images: reading one from a picture (a photo or screenshot of the PC's code, and the Simulator's tests),
/// and making one (tests). The live camera reads codes with AVFoundation (QRScannerView).
enum QRCode {
    /// the texts of the QR codes in the picture
    /// (Core Image's detector runs on the CPU, also in the Simulator, where Vision's barcode request cannot run)
    static func texts(in image: CGImage) throws -> [String] {
        let detector = CIDetector(ofType: CIDetectorTypeQRCode, context: nil,
                                  options: [CIDetectorAccuracy: CIDetectorAccuracyHigh])
        return (detector?.features(in: CIImage(cgImage: image)) ?? []).compactMap { ($0 as? CIQRCodeFeature)?.messageString }
    }

    /// a QR code of the text, `scale` pixels per module, with a white border
    static func image(of text: String, scale: CGFloat = 8) -> CGImage? {
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(text.utf8)
        filter.correctionLevel = "M"
        guard let output = filter.outputImage?.transformed(by: CGAffineTransform(scaleX: scale, y: scale)) else { return nil }
        let padded = output.transformed(by: CGAffineTransform(translationX: 4 * scale, y: 4 * scale))
            .composited(over: CIImage(color: .white).cropped(to: output.extent.insetBy(dx: -4 * scale, dy: -4 * scale)
                .offsetBy(dx: 4 * scale, dy: 4 * scale)))
        return CIContext().createCGImage(padded, from: padded.extent)
    }
}
