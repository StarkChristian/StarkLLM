import SwiftUI

/// StarkLLM's colours (the Android app's `ui/Theme.kt`, the desktop's logo): violet, a lighter violet in dark mode,
/// and the navy of the icon. The values live in the asset catalog, so light and dark mode switch by themselves.
enum Brand {
    static let violet = Color("BrandViolet")
    static let navy = Color("BrandNavy")
    static let logo = Image("Logo")

    /// the sRGB values in the asset catalog, as hex (checked by ThemeTests)
    static let violetHex = 0x8C14FC
    static let violetDarkHex = 0xB78CFF
    static let navyHex = 0x0A0D14
}
