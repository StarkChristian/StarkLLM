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
    var body: some View { Text(key).foregroundStyle(Brand.quiet) }
}

extension Section where Parent == QuietText, Content: View, Footer == EmptyView {
    @MainActor init(quiet key: LocalizedStringKey, @ViewBuilder content: () -> Content) {
        let header = QuietText(key)
        self.init(content: content, header: { header })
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

/// The icon of a button in the question field: it grows with the text, and not over the size of its button
struct FieldIcon: View {
    let name: String
    var weight = Font.Weight.semibold
    @ScaledMetric(relativeTo: .body) private var size = 17.0

    var body: some View {
        Image(systemName: name).font(.system(size: min(size, 26), weight: weight))
    }
}
