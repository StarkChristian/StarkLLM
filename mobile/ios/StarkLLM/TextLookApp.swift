import SwiftUI

// The parts of Settings > Text that only the app has (TextLook.swift is in the widget and the share extension too,
// for the headers and footers of lists).

/// The app with the chosen text size and font: the device's text size moved by the percent, and body text in the font
private struct TextLookModifier: ViewModifier {
    @AppStorage(TextLook.sizeKey) private var percent = TextLook.defaultSize
    @AppStorage(TextLook.fontKey) private var fontID = TextFont.system.rawValue
    @Environment(\.dynamicTypeSize) private var device

    func body(content: Content) -> some View {
        let font = TextFont(rawValue: fontID) ?? .system
        let size = TextLook.dynamicTypeSize(device, percent: percent)
        content
            .modifier(DefaultFont())
            .dynamicTypeSize(size)
            .environment(\.textFont, font)
    }
}

extension View {
    /// the text size and the font of Settings > Text; once, around the app's window
    func textLook() -> some View { modifier(TextLookModifier()) }
}
