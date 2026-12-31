import CoreGraphics
import Testing
@testable import StarkLLM

/// The camera on the pairing page: the numbers it is set with. A real camera is checked by hand (the Simulator has none).
struct ScanCameraTests {
    private let wide = 9.0 / 16

    @Test func theZoomGrowsWithTheNearestSharpDistance() {
        let lenses = [120, 150, 200, 240, 300].map { ScanCamera.zoom(nearest: $0, view: 70, ratio: wide, most: 10) }
        #expect(lenses == lenses.sorted() && lenses.allSatisfy { ScanCamera.zooms.contains(Double($0)) }, "\(lenses)")
        #expect(lenses.first == 1.5 && lenses.last == 2)
    }

    /// where the lens is sharp, a small code fills half of the picture with the chosen zoom (unless the zoom is at its end)
    @Test func theCodeIsLargeWhereTheLensIsSharp() {
        let nearest = 220, zoom = ScanCamera.zoom(nearest: nearest, view: 70, ratio: wide, most: 10)
        let width = 2 * tan(35 * Double.pi / 180) * wide * Double(nearest) / Double(zoom)
        #expect(abs(ScanCamera.code / width - ScanCamera.fill) < 0.01, "\(zoom)")
    }

    @Test func anUnknownLensGetsTheSmallZoom() {
        #expect(ScanCamera.zoom(nearest: -1, view: 70, ratio: wide, most: 10) == 1.5)
        #expect(ScanCamera.zoom(nearest: 200, view: 0, ratio: wide, most: 10) == 1.5)
        #expect(ScanCamera.zoom(nearest: 200, view: 70, ratio: 0, most: 10) == 1.5)
    }

    @Test func aCameraWithoutZoomStaysAsItIs() {
        #expect(ScanCamera.zoom(nearest: 240, view: 70, ratio: wide, most: 1) == 1)
        #expect(ScanCamera.zoom(nearest: 240, view: 70, ratio: wide, most: 1.2) == 1.2)
    }

    @Test func theExposureStepsDownWhileNothingIsRead() {
        #expect((1...10).map { ScanCamera.bias(second: $0, least: -8) } == [0, 0, -1, -2, -3, 0, -1, -2, -3, 0])
        #expect((1...10).allSatisfy { ScanCamera.bias(second: $0, least: -2) >= -2 }, "not below what the camera can do")
        #expect((1...10).allSatisfy { ScanCamera.bias(second: $0, least: 0) == 0 })
    }
}
