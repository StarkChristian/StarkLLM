import SwiftUI

/// StarkLLM's colours (the Android app's `ui/Theme.kt`, the desktop's logo): violet, a lighter violet in dark mode,
/// and the navy of the icon. The values live in the asset catalog, so light and dark mode switch by themselves.
enum Brand {
    static let violet = Color("BrandViolet")
    static let navy = Color("BrandNavy")
    static let logo = Image("Logo")
    /// Lucy, the robot of StarkLLM (the desktop app's and the Android app's), for the PC and its assistant
    static let lucy = Image("Lucy")
    /// Lucy at the size of a symbol in a list row; faint while the PC is not reachable
    static func lucyIcon(size: CGFloat = 26, reachable: Bool = true) -> some View {
        LucyIcon(size: size).saturation(reachable ? 1 : 0).opacity(reachable ? 1 : 0.55).accessibilityHidden(true)
    }
    /// behind white text, in dark mode too (there white on the lighter violet is only 2.6 to 1)
    static let fill = Color(red: 0x8C / 255.0, green: 0x14 / 255.0, blue: 0xFC / 255.0)
    /// amber that is readable as text in light and in dark mode
    static let amber = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(red: 1, green: 0.8, blue: 0.4, alpha: 1)
        : UIColor(red: 0.48, green: 0.29, blue: 0, alpha: 1) })

    /// green that stands out from its background (iOS's green in light mode does not)
    static let green = Color(UIColor { $0.userInterfaceStyle == .dark ? .systemGreen : UIColor(red: 0.10, green: 0.50, blue: 0.22, alpha: 1) })

    /// red that is readable as text, also on its own light background (iOS's red is not, at these sizes)
    static let red = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(red: 1, green: 0.5, blue: 0.47, alpha: 1)
        : UIColor(red: 0.72, green: 0.07, blue: 0.07, alpha: 1) })

    /// grey that is readable as small text (iOS's secondary grey is about 3.4 to 1)
    static let quiet = Color(UIColor { $0.userInterfaceStyle == .dark ? UIColor(red: 0.71, green: 0.71, blue: 0.73, alpha: 1)
        : UIColor(red: 0.36, green: 0.36, blue: 0.38, alpha: 1) })

    /// the sRGB values in the asset catalog, as hex (checked by ThemeTests)
    static let violetHex = 0x8C14FC
    static let violetDarkHex = 0xB78CFF
    static let navyHex = 0x0A0D14
}

/// Headers and footers of lists, readable (iOS's own grey is not)
struct QuietText: View {
    let key: LocalizedStringKey
    init(_ key: LocalizedStringKey) { self.key = key }
    var body: some View { Text(key).foregroundStyle(Brand.quiet).noteFont() }
}

extension Section where Parent == QuietText, Content: View, Footer == EmptyView {
    @MainActor init(quiet key: LocalizedStringKey, @ViewBuilder content: () -> Content) {
        let header = QuietText(key)
        self.init(content: content, header: { header })
    }
}

/// A large title of one long word is cut off with the largest text on a small screen
struct TitleSize: ViewModifier {
    @Environment(\.dynamicTypeSize) private var size

    func body(content: Content) -> some View {
        content.navigationBarTitleDisplayMode(size.isAccessibilitySize ? .inline : .automatic)
    }
}

/// The rows of lists: with the largest text sizes the icon stands above the text. Beside it, iOS lets the text run around
/// the icon, and a second line of text starts with the same gap.
struct RowLabelStyle: LabelStyle {
    @Environment(\.dynamicTypeSize) private var size

    func makeBody(configuration: Configuration) -> some View {
        if size.isAccessibilitySize {
            VStack(alignment: .leading, spacing: 6) {
                configuration.icon.foregroundStyle(.tint)
                configuration.title
            }
        } else {
            Label(configuration)
        }
    }
}

/// A capsule around three lines of large text cuts into it
struct ButtonShape: ViewModifier {
    @Environment(\.dynamicTypeSize) private var size

    func body(content: Content) -> some View {
        content.buttonBorderShape(size.isAccessibilitySize ? .roundedRectangle(radius: 14) : .automatic)
    }
}

/// Lucy grows with the text like the symbols of the other rows, up to 2.4 times: then she is as large as they are
private struct LucyIcon: View {
    let size: CGFloat
    @ScaledMetric(relativeTo: .body) private var scale: CGFloat = 1

    var body: some View {
        let side = size * min(max(scale, 1), 2.4)
        Brand.lucy.resizable().scaledToFit().frame(width: side, height: side)
    }
}

/// The round buttons beside the question grow with the text, up to 1.6 times, so the bar keeps room for the question.
/// Held long, they show large in the middle of the screen (the large content viewer).
struct BarScale: DynamicProperty {
    @ScaledMetric(relativeTo: .body) private var raw: CGFloat = 1
    var value: CGFloat { min(max(raw, 1), 1.6) }
}
