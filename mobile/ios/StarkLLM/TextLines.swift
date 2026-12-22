import SwiftUI

extension View {
    /// At most this many lines; no limit with the accessibility text sizes, where so few lines hold only a word or two each
    func lines(_ most: Int) -> some View { modifier(Lines(most: most)) }
}

private struct Lines: ViewModifier {
    @Environment(\.dynamicTypeSize) private var size
    let most: Int

    func body(content: Content) -> some View { content.lineLimit(size.isAccessibilitySize ? nil : most) }
}
