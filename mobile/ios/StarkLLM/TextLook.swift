import CoreText
import SwiftUI
import UIKit

/// The size and the font of the text (Settings > Text), as on the PC (frontend/src/utils/textLook.js): a size from 85 to
/// 200 percent and four fonts besides the system font. The size grows on top of the device's own text size: it moves
/// Dynamic Type for the whole app, so the limits that keep a screen in order (`.dynamicTypeSize(...)`) still hold.
enum TextLook {
    /// the keys in the app's settings, the PC's names
    static let sizeKey = "ui_font_size"
    static let fontKey = "ui_font"
    static let sizes = [85, 90, 100, 110, 125, 150, 175, 200]
    static let defaultSize = 100

    /// the nearest of `sizes`; nothing or a wrong value is the normal size
    static func size(of value: Int?) -> Int {
        guard let value, value > 0 else { return defaultSize }
        return sizes.reduce(defaultSize) { abs($1 - value) < abs($0 - value) ? $1 : $0 }
    }

    /// dir 1: one step bigger, -1: one smaller, 0: back to normal
    static func step(_ size: Int, _ dir: Int) -> Int {
        guard dir != 0, let at = sizes.firstIndex(of: self.size(of: size)) else { return defaultSize }
        return sizes[min(sizes.count - 1, max(0, at + (dir > 0 ? 1 : -1)))]
    }

    static func savedSize(_ defaults: UserDefaults) -> Int {
        size(of: defaults.object(forKey: sizeKey) == nil ? nil : defaults.integer(forKey: sizeKey))
    }

    static func savedFont(_ defaults: UserDefaults) -> TextFont {
        TextFont(rawValue: defaults.string(forKey: fontKey) ?? "") ?? .system
    }

    static func save(size: Int, _ defaults: UserDefaults) { defaults.set(self.size(of: size), forKey: sizeKey) }
    static func save(font: TextFont, _ defaults: UserDefaults) { defaults.set(font.rawValue, forKey: fontKey) }

    /// the size of body text in points at each of iOS's text sizes (Apple's table for Dynamic Type)
    static let bodyPoints: [(DynamicTypeSize, Double)] = [
        (.xSmall, 14), (.small, 15), (.medium, 16), (.large, 17), (.xLarge, 19), (.xxLarge, 21), (.xxxLarge, 23),
        (.accessibility1, 28), (.accessibility2, 33), (.accessibility3, 40), (.accessibility4, 47), (.accessibility5, 53),
    ]

    /// The device's text size moved by `percent`: the iOS size whose body text is nearest to that percent of the device's
    /// (on a tie the smaller one). Every size other than 100 % moves at least one step, so a step is never lost; at the
    /// ends of iOS's sizes it stops.
    static func dynamicTypeSize(_ device: DynamicTypeSize, percent: Int) -> DynamicTypeSize {
        let percent = size(of: percent)
        guard percent != defaultSize, let at = bodyPoints.firstIndex(where: { $0.0 == device }) else { return device }
        let target = bodyPoints[at].1 * Double(percent) / 100
        var best = 0
        for (i, entry) in bodyPoints.enumerated() where abs(entry.1 - target) < abs(bodyPoints[best].1 - target) - 0.001 { best = i }
        if percent > defaultSize { best = max(best, min(at + 1, bodyPoints.count - 1)) }
        if percent < defaultSize { best = min(best, max(at - 1, 0)) }
        return bodyPoints[best].0
    }
}

/// The fonts to choose from: the system font, or one that comes with the app (StarkLLM/Resources/Fonts, the PC's files,
/// with their OFL licences). They have Latin letters only: Persian, Arabic, Chinese and Japanese text keeps the system's
/// letters, which iOS takes for every letter a font does not have.
enum TextFont: String, CaseIterable, Identifiable {
    case system, inter, readable, book, dyslexic
    var id: String { rawValue }

    /// the files: Latin first, then the rest of the Latin letters (Turkish, Polish ...), as on the PC
    var files: [String] {
        switch self {
        case .system: []
        case .inter: ["inter-latin-wght-normal", "inter-latin-ext-wght-normal"]
        case .readable: ["atkinson-hyperlegible-next-latin-wght-normal", "atkinson-hyperlegible-next-latin-ext-wght-normal"]
        case .book: ["literata-latin-wght-normal", "literata-latin-ext-wght-normal"]
        case .dyslexic: ["opendyslexic-latin-400-normal"]
        }
    }

    /// the name in the list; Inter is a name in every language
    var name: Text {
        switch self {
        case .system: Text("font_standard")
        case .inter: Text(verbatim: "Inter")
        case .readable: Text("font_readable")
        case .book: Text("font_book")
        case .dyslexic: Text("font_dyslexic")
        }
    }
}

/// The bundled fonts, read once. They are not registered with the system: the Latin and the Latin Extended file of a font
/// have the same name, so the first is used with the second behind it (a cascade list), and then the system's fonts.
@MainActor enum BundledFonts {
    private static var descriptors: [String: CTFontDescriptor] = [:]
    private static var made: [String: CTFont] = [:]
    /// the axis of the weight ('wght')
    private static let weightAxis = 0x7767_6874

    static func descriptor(_ file: String, bundle: Bundle = .main) -> CTFontDescriptor? {
        if let known = descriptors[file] { return known }
        guard let url = bundle.url(forResource: file, withExtension: "woff2"), let data = try? Data(contentsOf: url),
              let all = CTFontManagerCreateFontDescriptorsFromData(data as CFData) as? [CTFontDescriptor], !all.isEmpty else { return nil }
        // a variable font gives one descriptor per named weight: the regular one, whose weight is then set
        let name = { (d: CTFontDescriptor) in CTFontDescriptorCopyAttribute(d, kCTFontNameAttribute) as? String ?? "" }
        let found = all.first { name($0).hasSuffix("-Regular") } ?? all[0]
        descriptors[file] = found
        return found
    }

    /// the font at `points` and `weight` (100 ... 900), or nil when its file cannot be read
    /// the slant of italic text: the bundled fonts have upright letters only, and iOS does not slant them by itself
    static let slant = tan(12 * Double.pi / 180)

    static func font(_ choice: TextFont, points: CGFloat, weight: Int, italic: Bool = false) -> CTFont? {
        let key = "\(choice.rawValue)/\(points)/\(weight)/\(italic)"
        if let known = made[key] { return known }
        let variation = [weightAxis: weight] as CFDictionary
        let parts = choice.files.compactMap { descriptor($0) }.map {
            CTFontDescriptorCreateCopyWithAttributes($0, [kCTFontVariationAttribute: variation] as CFDictionary)
        }
        guard var main = parts.first else { return nil }
        if parts.count > 1 {
            main = CTFontDescriptorCreateCopyWithAttributes(main, [kCTFontCascadeListAttribute: Array(parts.dropFirst())] as CFDictionary)
        }
        var matrix = CGAffineTransform(a: 1, b: 0, c: CGFloat(slant), d: 1, tx: 0, ty: 0)
        let font = italic ? CTFontCreateWithFontDescriptor(main, points, &matrix) : CTFontCreateWithFontDescriptor(main, points, nil)
        made[key] = font
        return font
    }
}

extension Font.Weight {
    /// the weight as the number of the 'wght' axis
    var axisValue: Int {
        switch self {
        case .ultraLight: 200
        case .thin: 100
        case .light: 300
        case .medium: 500
        case .semibold: 600
        case .bold: 700
        case .heavy: 800
        case .black: 900
        default: 400
        }
    }
}

extension Font.TextStyle {
    var uiStyle: UIFont.TextStyle {
        switch self {
        case .largeTitle: .largeTitle
        case .title: .title1
        case .title2: .title2
        case .title3: .title3
        case .headline: .headline
        case .subheadline: .subheadline
        case .callout: .callout
        case .footnote: .footnote
        case .caption: .caption1
        case .caption2: .caption2
        default: .body
        }
    }

    /// iOS's own weight of the style: headlines are semibold
    var weight: Font.Weight { self == .headline ? .semibold : .regular }

    /// the size in points at an iOS text size
    func points(at size: DynamicTypeSize) -> CGFloat {
        UIFont.preferredFont(forTextStyle: uiStyle, compatibleWith: UITraitCollection(preferredContentSizeCategory: UIContentSizeCategory(size))).pointSize
    }
}

extension TextFont {
    /// the language of the app ("fa", "zh" ...)
    static var appLanguage: String? { Bundle.main.preferredLocalizations.first.map { String($0.prefix { $0 != "-" }) } }

    /// The font for text of a direction. "For dyslexia" changes Latin text only: right-to-left text, and the whole app in
    /// Arabic, Persian, Chinese and Japanese, keeps the system font (OpenDyslexic's wide spaces and its one weight would
    /// stand between the words and take their bold). The other fonts keep their spaces narrow and their weights.
    func used(in direction: LayoutDirection, language: String? = TextFont.appLanguage) -> TextFont {
        guard self == .dyslexic else { return self }
        return direction == .rightToLeft || ["ar", "fa", "zh", "ja"].contains(language ?? "") ? .system : self
    }

    /// the font of a run of text that is bold or italic; nil for the system font, where SwiftUI makes them
    @MainActor func run(_ style: Font.TextStyle, weight: Font.Weight? = nil, bold: Bool, italic: Bool, size: DynamicTypeSize) -> Font? {
        guard self != .system, bold || italic else { return nil }
        var axis = (weight ?? style.weight).axisValue
        if bold { axis = max(axis, Font.Weight.bold.axisValue) }
        return BundledFonts.font(self, points: style.points(at: size), weight: axis, italic: italic).map { Font($0) }
    }

    /// the font of a text style: the system's, or the chosen one at the size iOS gives that style
    @MainActor func font(_ style: Font.TextStyle, weight: Font.Weight? = nil, size: DynamicTypeSize) -> Font {
        let weight = weight ?? style.weight
        guard self != .system, let font = BundledFonts.font(self, points: style.points(at: size), weight: weight.axisValue) else {
            return .system(style, weight: weight)
        }
        return Font(font)
    }
}

private struct TextFontKey: EnvironmentKey {
    static let defaultValue = TextFont.system
}

extension EnvironmentValues {
    /// the font chosen in Settings > Text
    var textFont: TextFont {
        get { self[TextFontKey.self] }
        set { self[TextFontKey.self] = newValue }
    }
}

/// a text style in the chosen font, at the text size where it stands (with its limit, if one is set around it)
private struct AppFont: ViewModifier {
    let style: Font.TextStyle
    let weight: Font.Weight?
    @Environment(\.textFont) private var font
    @Environment(\.dynamicTypeSize) private var size
    @Environment(\.layoutDirection) private var direction

    func body(content: Content) -> some View { content.font(font.used(in: direction).font(style, weight: weight, size: size)) }
}

/// Body text in a bundled font around everything that sets no style of its own. With the system font nothing is set,
/// so lists keep their own styles (their headers and footers are smaller).
struct DefaultFont: ViewModifier {
    @Environment(\.textFont) private var font
    @Environment(\.dynamicTypeSize) private var size
    @Environment(\.layoutDirection) private var direction

    func body(content: Content) -> some View {
        if font == .system { content } else { content.font(font.used(in: direction).font(.body, size: size)) }
    }
}

/// The headers and footers of lists: the list makes them smaller, but not when a bundled font is set around them
private struct NoteFont: ViewModifier {
    @Environment(\.textFont) private var font
    @Environment(\.dynamicTypeSize) private var size
    @Environment(\.layoutDirection) private var direction

    func body(content: Content) -> some View {
        if font == .system { content } else { content.font(font.used(in: direction).font(.footnote, size: size)) }
    }
}

extension View {
    /// `.font(style)` in the font chosen in Settings > Text
    func appFont(_ style: Font.TextStyle, weight: Font.Weight? = nil) -> some View { modifier(AppFont(style: style, weight: weight)) }

    /// A limit of the text size, also for the chosen font (which has a fixed size once it is made): text inside that sets
    /// no style of its own is body text at the limited size.
    func textSizeLimit(_ range: PartialRangeThrough<DynamicTypeSize>) -> some View {
        modifier(DefaultFont()).dynamicTypeSize(range)
    }

    /// the text of a list's header or footer in the chosen font
    func noteFont() -> some View { modifier(NoteFont()) }

}
