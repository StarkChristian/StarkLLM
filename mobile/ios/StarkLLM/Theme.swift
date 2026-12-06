import SwiftUI

/// StarkLLM's colours (the Android app's `ui/Theme.kt`, the desktop's logo): violet, a lighter violet in dark mode,
/// and the navy of the icon. The values live in the asset catalog, so light and dark mode switch by themselves.
enum Brand {
    static let violet = Color("BrandViolet")
    static let navy = Color("BrandNavy")
    static let logo = Image("Logo")
    /// amber that is readable as text in light and in dark mode
    static let amber = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(red: 1, green: 0.8, blue: 0.4, alpha: 1)
        : UIColor(red: 0.48, green: 0.29, blue: 0, alpha: 1) })

    /// the sRGB values in the asset catalog, as hex (checked by ThemeTests)
    static let violetHex = 0x8C14FC
    static let violetDarkHex = 0xB78CFF
    static let navyHex = 0x0A0D14
}

/// The round buttons beside the question grow with the text, up to 1.6 times, so the bar keeps room for the question.
/// Held long, they show large in the middle of the screen (the large content viewer).
struct BarScale: DynamicProperty {
    @ScaledMetric(relativeTo: .body) private var raw: CGFloat = 1
    var value: CGFloat { min(max(raw, 1), 1.6) }
}
