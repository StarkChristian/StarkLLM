import Testing
import UIKit
@testable import StarkLLM

/// The brand colours in the asset catalog are the ones of the Android app and the desktop logo.
struct ThemeTests {
    private func hex(_ name: String, _ style: UIUserInterfaceStyle) throws -> Int {
        let color = try #require(UIColor(named: name, in: .main, compatibleWith: nil))
        let resolved = color.resolvedColor(with: UITraitCollection(userInterfaceStyle: style))
        var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0, a: CGFloat = 0
        #expect(resolved.getRed(&r, green: &g, blue: &b, alpha: &a))
        return (Int((r * 255).rounded()) << 16) | (Int((g * 255).rounded()) << 8) | Int((b * 255).rounded())
    }

    @Test func violetInLightAndDarkMode() throws {
        #expect(try hex("BrandViolet", .light) == Brand.violetHex)
        #expect(try hex("BrandViolet", .dark) == Brand.violetDarkHex)
        #expect(try hex("AccentColor", .light) == Brand.violetHex)
    }

    @Test func navy() throws {
        #expect(try hex("BrandNavy", .light) == Brand.navyHex)
        #expect(try hex("BrandNavy", .dark) == Brand.navyHex)
    }

    @Test func logoIsInTheCatalog() {
        #expect(UIImage(named: "Logo", in: .main, compatibleWith: nil) != nil)
    }
}
