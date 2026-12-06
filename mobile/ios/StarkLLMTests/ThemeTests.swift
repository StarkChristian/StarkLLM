import SwiftUI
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

    /// text in a colour of the app: 4.5 to 1 (WCAG AA), also on the light red and orange behind warnings
    @Test func textColoursAreReadable() throws {
        for style in [UIUserInterfaceStyle.light, .dark] {
            let traits = UITraitCollection(userInterfaceStyle: style)
            func rgb(_ c: UIColor) -> [CGFloat] {
                var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0, a: CGFloat = 0
                c.resolvedColor(with: traits).getRed(&r, green: &g, blue: &b, alpha: &a)
                return [r, g, b]
            }
            func luminance(_ c: [CGFloat]) -> CGFloat {
                let l = c.map { $0 <= 0.04045 ? $0 / 12.92 : pow(($0 + 0.055) / 1.055, 2.4) }
                return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2]
            }
            #expect(1.05 / (luminance(rgb(UIColor(Brand.fill))) + 0.05) >= 4.5, "white on violet \(style.rawValue)")
            for ground in [UIColor.systemBackground, .systemGroupedBackground, .secondarySystemBackground, .secondarySystemGroupedBackground,
                           .tertiarySystemBackground] {
                let (a, b) = (luminance(rgb(UIColor(Brand.quiet))), luminance(rgb(ground)))
                #expect((max(a, b) + 0.05) / (min(a, b) + 0.05) >= 4.5, "quiet \(style.rawValue)")
            }
            for (text, tint, part) in [(Brand.red, UIColor.systemRed, 0.12), (Brand.amber, .systemOrange, 0.14)] {
                for ground in [UIColor.systemBackground, .secondarySystemGroupedBackground] {
                    let (t, g) = (rgb(tint), rgb(ground))
                    let over: [CGFloat] = (0..<3).map { t[$0] * CGFloat(part) + g[$0] * CGFloat(1 - part) }
                    for behind in [rgb(ground), over] {
                        let (a, b) = (luminance(rgb(UIColor(text))), luminance(behind))
                        #expect((max(a, b) + 0.05) / (min(a, b) + 0.05) >= 4.5, "\(text) \(style.rawValue)")
                    }
                }
            }
        }
    }

    @Test func navy() throws {
        #expect(try hex("BrandNavy", .light) == Brand.navyHex)
        #expect(try hex("BrandNavy", .dark) == Brand.navyHex)
    }

    @Test func logoIsInTheCatalog() {
        #expect(UIImage(named: "Logo", in: .main, compatibleWith: nil) != nil)
    }
}
