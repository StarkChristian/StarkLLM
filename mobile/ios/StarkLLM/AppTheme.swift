import SwiftUI

/// A drawn background of some themes, as on the PC (frontend/src/index.css) and in the Android app (ui/Themes.kt)
enum Pattern { case doodle }

/// A theme of StarkLLM, as the Android app's `AppTheme` (ui/Themes.kt) and the PC's (frontend/src/utils/themes.js): the
/// same ids and colours, so the phone looks like the PC it belongs to. The colours are sRGB hex values.
struct AppTheme: Equatable, Identifiable {
    let id: String
    let bgHex: Int
    let cardHex: Int
    let accentHex: Int
    let brightHex: Int
    let gradientHex: [Int]
    var light = false
    var pattern: Pattern?

    var bg: Color { Color(hex: bgHex) }
    var card: Color { Color(hex: cardHex) }
    var accent: Color { Color(hex: accentHex) }
    var bright: Color { Color(hex: brightHex) }
    var gradient: [Color] { gradientHex.map { Color(hex: $0) } }
    var colorScheme: ColorScheme { light ? .light : .dark }
    /// text, icons and controls in the theme's colour: the accent on light themes, its brighter tone on dark ones
    var tintHex: Int { light ? accentHex : brightHex }
    var tint: Color { Color(hex: tintHex) }
    /// behind white text (filled buttons, the user's own messages): the accent, darkened just enough for 4.5:1
    var fillHex: Int { Contrast.darkened(accentHex, under: 0xFFFFFF) }
    var fill: Color { Color(hex: fillHex) }
    /// the accent's glow at its strongest (top right). Android has 30 % on dark themes; here 24 %, so that the red of
    /// warnings keeps 4.5:1 over it too (ThemeTests)
    var auraStrength: Double { light ? 0.13 : 0.24 }

    /// Doodle Night, the default on every device (the owner's choice for 2.8.1, as on the PC and the Android app)
    static let doodleNight = AppTheme(id: "doodle-night", bgHex: 0x0B141A, cardHex: 0x1F2C33, accentHex: 0x14B8A6,
                                      brightHex: 0x2DD4BF, gradientHex: [0x14B8A6, 0x06B6D4], pattern: .doodle)
    static let all = [doodleNight]
    /// the key of the chosen theme in the app's settings
    static let key = "theme"
    static let defaultID = doodleNight.id

    /// the widget follows the Home Screen's light or dark mode, not the app's theme: Doodle Night's colour where it is
    /// dark, Doodle's darker teal where it is light (both 4.5:1 on the widget's ground)
    static let widgetAccentDarkHex = 0x2DD4BF
    static let widgetAccentLightHex = 0x0F766E
    static let widgetAccent = Color(UIColor { traits in
        let hex = traits.userInterfaceStyle == .dark ? widgetAccentDarkHex : widgetAccentLightHex
        return UIColor(red: CGFloat((hex >> 16) & 255) / 255, green: CGFloat((hex >> 8) & 255) / 255, blue: CGFloat(hex & 255) / 255, alpha: 1)
    })

    /// the chosen theme, for a view in a window of its own (the lock screen), which does not get the app's environment
    static var current: AppTheme { named(UserDefaults.standard.string(forKey: key) ?? defaultID) }

    /// the theme of an id; an unknown one (a theme of the PC the phone does not have yet) gives the default
    static func named(_ id: String) -> AppTheme { all.first { $0.id == id } ?? doodleNight }
}

extension Color {
    init(hex: Int) {
        self.init(.sRGB, red: Double((hex >> 16) & 255) / 255, green: Double((hex >> 8) & 255) / 255,
                  blue: Double(hex & 255) / 255, opacity: 1)
    }
}

/// WCAG 2.1 contrast of sRGB colours
enum Contrast {
    static func luminance(_ hex: Int) -> Double {
        let l = [16, 8, 0].map { shift -> Double in
            let c = Double((hex >> shift) & 255) / 255
            return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4)
        }
        return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2]
    }

    static func ratio(_ a: Int, _ b: Int) -> Double {
        let (x, y) = (luminance(a), luminance(b))
        return (max(x, y) + 0.05) / (min(x, y) + 0.05)
    }

    /// `hex` moved toward black in small steps until `text` on it reaches 4.5:1
    static func darkened(_ hex: Int, under text: Int) -> Int {
        var c = hex
        var amount = 0.0
        while ratio(c, text) < 4.5, amount < 1 {
            amount += 0.02
            c = [16, 8, 0].reduce(0) { sum, shift in
                sum | (Int((Double((hex >> shift) & 255) * (1 - amount)).rounded()) << shift)
            }
        }
        return c
    }
}

private struct ThemeKey: EnvironmentKey {
    static let defaultValue = AppTheme.doodleNight
}

extension EnvironmentValues {
    /// the theme in use (StarkLLMApp puts it here)
    var appTheme: AppTheme {
        get { self[ThemeKey.self] }
        set { self[ThemeKey.self] = newValue }
    }
}

/// The theme's background: its colour, the drawing of the pattern themes (seeded, so it does not change), and a soft
/// glow of the accent, as the Android app draws it (ui/Themes.kt ThemeBackground, ui/Glass.kt aura)
struct ThemeBackground: View {
    let theme: AppTheme

    var body: some View {
        Canvas { ctx, size in
            ctx.fill(Path(CGRect(origin: .zero, size: size)), with: .color(theme.bg))
            if theme.pattern == .doodle { Self.doodles(&ctx, size: size, theme: theme) }
            Self.aura(&ctx, size: size, theme: theme)
        }
        .ignoresSafeArea()
        .accessibilityHidden(true)
        .allowsHitTesting(false)
    }

    /// little drawings in a loose grid: hearts, stars, letters, dolls and circles, faint, each a little turned
    static func doodles(_ ctx: inout GraphicsContext, size: CGSize, theme: AppTheme) {
        var r = SeededRandom(seed: UInt64(truncatingIfNeeded: theme.id.utf8.reduce(5381) { ($0 << 5) &+ $0 &+ Int($1) }))
        let ink = Color(hex: theme.light ? 0x8A7560 : 0x8FB7C3).opacity(theme.light ? 0.16 : 0.10)
        let cell: CGFloat = 64
        let s: CGFloat = 9
        let stroke = StrokeStyle(lineWidth: 1.4, lineJoin: .round)
        var y = cell / 2
        var row = 0
        while y < size.height + cell {
            var x = row % 2 == 0 ? cell / 2 : cell
            while x < size.width + cell {
                let c = CGPoint(x: x + r.next() * 14 / 3, y: y + r.next() * 14 / 3)   // 14 px of Android, in points
                let turn = Angle.degrees(r.next() * 50 - 25)
                var path = Path()
                switch Int(r.next() * 5) {
                case 0: path = heart(s)
                case 1: path = star(s, points: 5)
                case 2:   // a letter
                    path.addRect(CGRect(x: -s, y: -s * 0.7, width: s * 2, height: s * 1.4))
                    path.move(to: CGPoint(x: -s, y: -s * 0.7))
                    path.addLine(to: CGPoint(x: 0, y: s * 0.1))
                    path.addLine(to: CGPoint(x: s, y: -s * 0.7))
                case 3:   // a little doll
                    path.addEllipse(in: CGRect(x: -s * 0.4, y: -s * 1.0, width: s * 0.8, height: s * 0.8))
                    path.move(to: CGPoint(x: 0, y: -s * 0.2))
                    path.addLine(to: CGPoint(x: -s * 0.6, y: s * 0.8))
                    path.addLine(to: CGPoint(x: s * 0.6, y: s * 0.8))
                    path.closeSubpath()
                default: path.addEllipse(in: CGRect(x: -s * 0.5, y: -s * 0.5, width: s, height: s))
                }
                let placed = path.applying(CGAffineTransform(rotationAngle: turn.radians)).applying(CGAffineTransform(translationX: c.x, y: c.y))
                ctx.stroke(placed, with: .color(ink), style: stroke)
                x += cell
            }
            y += cell * 0.86
            row += 1
        }
    }

    /// the accent's glow: strongest at the top right, a weaker one at the left
    static func aura(_ ctx: inout GraphicsContext, size: CGSize, theme: AppTheme) {
        let strength = theme.auraStrength
        let rect = Path(CGRect(origin: .zero, size: size))
        let longest = max(size.width, size.height)
        ctx.fill(rect, with: .radialGradient(Gradient(colors: [theme.accent.opacity(strength), .clear]),
                                             center: CGPoint(x: size.width * 0.85, y: -size.height * 0.04),
                                             startRadius: 0, endRadius: longest * 0.62))
        ctx.fill(rect, with: .radialGradient(Gradient(colors: [theme.accent.opacity(strength * 0.45), .clear]),
                                             center: CGPoint(x: 0, y: size.height * 0.55), startRadius: 0, endRadius: longest * 0.45))
    }

    private static func heart(_ s: CGFloat) -> Path {
        var p = Path()
        p.move(to: CGPoint(x: 0, y: s * 0.8))
        p.addCurve(to: CGPoint(x: 0, y: -s * 0.4), control1: CGPoint(x: -s * 1.4, y: -s * 0.2), control2: CGPoint(x: -s * 0.6, y: -s * 1.2))
        p.addCurve(to: CGPoint(x: 0, y: s * 0.8), control1: CGPoint(x: s * 0.6, y: -s * 1.2), control2: CGPoint(x: s * 1.4, y: -s * 0.2))
        p.closeSubpath()
        return p
    }

    private static func star(_ s: CGFloat, points: Int) -> Path {
        var p = Path()
        for i in 0..<(points * 2) {
            let radius = i % 2 == 0 ? s : s * 0.45
            let a = Double.pi * Double(i) / Double(points) - Double.pi / 2
            let pt = CGPoint(x: cos(a) * radius, y: sin(a) * radius)
            if i == 0 { p.move(to: pt) } else { p.addLine(to: pt) }
        }
        p.closeSubpath()
        return p
    }
}

/// A small random generator with a seed, so the drawing is the same at every start (SplitMix64)
struct SeededRandom {
    private var state: UInt64
    init(seed: UInt64) { state = seed }
    /// the next number in 0 ..< 1
    mutating func next() -> Double {
        state &+= 0x9E3779B97F4A7C15
        var z = state
        z = (z ^ (z >> 30)) &* 0xBF58476D1CE4E5B9
        z = (z ^ (z >> 27)) &* 0x94D049BB133111EB
        z ^= z >> 31
        return Double(z >> 11) / Double(1 << 53)
    }
}

/// The theme's card colour as a style (panels inside a screen: the question field, quotes, tables, sources)
struct ThemeCard: ShapeStyle {
    func resolve(in environment: EnvironmentValues) -> Color { environment.appTheme.card }
}

/// The theme's background, nearly opaque, for bars over the content (the question bar)
struct ThemeBar: ShapeStyle {
    var opacity = 0.92
    func resolve(in environment: EnvironmentValues) -> Color { environment.appTheme.bg.opacity(opacity) }
}

extension ShapeStyle where Self == ThemeCard {
    /// the theme's card colour
    static var themeCard: ThemeCard { ThemeCard() }
}

extension ShapeStyle where Self == ThemeBar {
    /// the theme's background for a bar over the content
    static var themeBar: ThemeBar { ThemeBar() }
}

/// A screen on the theme's background: lists and forms show it between their cards
struct ThemedScreen: ViewModifier {
    @Environment(\.appTheme) private var theme

    func body(content: Content) -> some View {
        content
            .scrollContentBackground(.hidden)
            .background { ThemeBackground(theme: theme) }
            .toolbarBackground(.themeBar, for: .navigationBar)
    }
}

/// The rows of a list on the theme's card colour
struct ThemedRows: ViewModifier {
    @Environment(\.appTheme) private var theme

    func body(content: Content) -> some View {
        content.listRowBackground(theme.card)
    }
}

extension View {
    /// the theme's background behind this screen
    func themedScreen() -> some View { modifier(ThemedScreen()) }
    /// the theme's card colour behind these list rows
    func themedRows() -> some View { modifier(ThemedRows()) }
    /// the whole theme for a view in a window of its own (the lock screen, the share sheet): colours, tint, background
    func themed(_ theme: AppTheme) -> some View {
        environment(\.appTheme, theme).preferredColorScheme(theme.colorScheme).tint(theme.tint)
    }
}
