import SwiftUI
import Testing
import UIKit
@testable import StarkLLM

/// The brand colours in the asset catalog are the ones of the Android app and the desktop logo; the theme is the PC's.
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

    /// Doodle Night is the default on every device (2.8.1), with the colours of the PC and the Android app (ui/Themes.kt)
    @Test func doodleNightIsTheDefault() {
        #expect(AppTheme.key == "theme")
        #expect(AppTheme.defaultID == "doodle-night")
        #expect(AppTheme.named("not-a-theme") == .doodleNight)
        let t = AppTheme.named("doodle-night")
        #expect([t.bgHex, t.cardHex, t.accentHex, t.brightHex] == [Int]([0x0B141A, 0x1F2C33, 0x14B8A6, 0x2DD4BF]))
        #expect(t.gradientHex == [Int]([0x14B8A6, 0x06B6D4]))
        #expect(t.pattern == .doodle)
        #expect(!t.light && t.colorScheme == .dark)
    }

    /// text on the theme's background and on its cards: 4.5 to 1 (WCAG AA) for the app's text colours in dark mode,
    /// the theme's colour as text and white on its filled buttons
    @Test func doodleNightIsReadable() throws {
        let t = AppTheme.doodleNight
        let dark = UITraitCollection(userInterfaceStyle: .dark)
        func hex(_ c: UIColor) -> Int {
            var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0, a: CGFloat = 0
            c.resolvedColor(with: dark).getRed(&r, green: &g, blue: &b, alpha: &a)
            return [r, g, b].reduce(0) { ($0 << 8) | Int(($1 * 255).rounded()) }
        }
        let texts: [(String, Int)] = [("label", hex(.label)), ("quiet", hex(UIColor(Brand.quiet))), ("red", hex(UIColor(Brand.red))),
                                      ("amber", hex(UIColor(Brand.amber))), ("green", hex(UIColor(Brand.green))), ("tint", t.tintHex)]
        // the background under the accent's glow at its strongest (ThemeBackground.aura, at the top right)
        var glow = 0
        for shift in [16, 8, 0] {
            let accent = Double((t.accentHex >> shift) & 255)
            let ground = Double((t.bgHex >> shift) & 255)
            let mixed: Double = accent * t.auraStrength + ground * (1 - t.auraStrength)
            glow |= Int(mixed.rounded()) << shift
        }
        for (name, text) in texts {
            for (ground, g) in [("background", t.bgHex), ("background under the glow", glow), ("card", t.cardHex)] {
                #expect(Contrast.ratio(text, g) >= 4.5, "\(name) on the \(ground): \(Contrast.ratio(text, g))")
            }
        }
        #expect(Contrast.ratio(0xFFFFFF, t.fillHex) >= 4.5, "white on the filled buttons")
        #expect(Contrast.ratio(0xFFFFFF, t.accentHex) < 4.5, "the accent itself would not do, so the check is not empty")
        // the widget: its own ground follows the Home Screen
        #expect(Contrast.ratio(AppTheme.widgetAccentDarkHex, hex(.systemBackground)) >= 4.5)
        #expect(Contrast.ratio(AppTheme.widgetAccentLightHex, 0xFFFFFF) >= 4.5)
    }

    /// the drawing is the same at every start
    @Test func patternIsSeeded() {
        var a = SeededRandom(seed: 42), b = SeededRandom(seed: 42)
        let first = (0..<5).map { _ in a.next() }
        #expect(first == (0..<5).map { _ in b.next() })
        #expect(first.allSatisfy { (0..<1).contains($0) })
    }

    @Test func logoIsInTheCatalog() {
        #expect(UIImage(named: "Logo", in: .main, compatibleWith: nil) != nil)
    }
}
