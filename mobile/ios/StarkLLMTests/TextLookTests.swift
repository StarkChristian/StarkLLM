import CoreText
import SwiftUI
import Testing
@testable import StarkLLM

/// The size and the font of the text (Settings > Text): the steps as on the PC, the size on top of the device's text
/// size, what is saved, and the fonts that come with the app.
@MainActor struct TextLookTests {
    private func defaults() -> UserDefaults { UserDefaults(suiteName: UUID().uuidString)! }

    @Test func theStepsAreThoseOfThePC() {
        #expect(TextLook.sizes == [85, 90, 100, 110, 125, 150, 175, 200])
        #expect(TextLook.defaultSize == 100)
    }

    @Test func aSizeIsOneOfTheSteps() {
        #expect(TextLook.size(of: nil) == 100)
        #expect(TextLook.size(of: 0) == 100 && TextLook.size(of: -20) == 100)
        #expect(TextLook.size(of: 87) == 85 && TextLook.size(of: 130) == 125 && TextLook.size(of: 1000) == 200)
        for size in TextLook.sizes { #expect(TextLook.size(of: size) == size) }
    }

    @Test func oneStepBiggerOrSmallerAndBack() {
        #expect(TextLook.step(100, 1) == 110 && TextLook.step(100, -1) == 90)
        #expect(TextLook.step(200, 1) == 200 && TextLook.step(85, -1) == 85)
        #expect(TextLook.step(175, 0) == 100)
        #expect(TextLook.step(130, 1) == 150)
    }

    /// with the device's normal text size every step is a size of its own, each bigger than the one before
    @Test func everyStepIsASizeOfItsOwn() {
        let shown = TextLook.sizes.map { TextLook.dynamicTypeSize(.large, percent: $0) }
        #expect(shown == [.xSmall, .small, .large, .xLarge, .xxLarge, .xxxLarge, .accessibility1, .accessibility2])
    }

    @Test func theSizeGrowsOnTopOfTheDevicesOwn() {
        #expect(TextLook.dynamicTypeSize(.xxxLarge, percent: 100) == .xxxLarge)
        // 110 % of 23 points is nearer 23 than 28, but a step is never lost
        #expect(TextLook.dynamicTypeSize(.xxxLarge, percent: 110) == .accessibility1)
        #expect(TextLook.dynamicTypeSize(.accessibility1, percent: 85) == .xxxLarge)
        #expect(TextLook.dynamicTypeSize(.xSmall, percent: 200) == .accessibility1)
    }

    @Test func itStopsAtTheEndsOfIOSSizes() {
        #expect(TextLook.dynamicTypeSize(.accessibility5, percent: 200) == .accessibility5)
        #expect(TextLook.dynamicTypeSize(.xSmall, percent: 85) == .xSmall)
    }

    @Test(arguments: TextLook.bodyPoints.map { $0.0 })
    func biggerNeverGivesSmaller(device: DynamicTypeSize) {
        let shown = TextLook.sizes.map { TextLook.dynamicTypeSize(device, percent: $0) }
        #expect(zip(shown, shown.dropFirst()).allSatisfy { $0 <= $1 }, "\(device): \(shown)")
        #expect(shown[TextLook.sizes.firstIndex(of: 100)!] == device)
    }

    @Test func theChoicesAreSaved() {
        let saved = defaults()
        #expect(TextLook.savedSize(saved) == 100 && TextLook.savedFont(saved) == .system)
        TextLook.save(size: 130, saved)
        TextLook.save(font: .book, saved)
        #expect(saved.integer(forKey: "ui_font_size") == 125 && saved.string(forKey: "ui_font") == "book")
        #expect(TextLook.savedSize(saved) == 125 && TextLook.savedFont(saved) == .book)
    }

    @Test func aWrongSavedValueGivesTheDefault() {
        let saved = defaults()
        saved.set("huge", forKey: TextLook.sizeKey)
        saved.set("comic", forKey: TextLook.fontKey)
        #expect(TextLook.savedSize(saved) == 100 && TextLook.savedFont(saved) == .system)
    }

    @Test func theTextStylesHaveIOSSizes() {
        #expect(Font.TextStyle.body.points(at: .large) == 17)
        #expect(Font.TextStyle.footnote.points(at: .large) == 13)
        #expect(Font.TextStyle.body.points(at: .accessibility2) > Font.TextStyle.body.points(at: .xxxLarge))
    }

    /// every font comes with the app, with its licence, and has its letters for every Latin language of the app
    @Test(arguments: TextFont.allCases.filter { $0 != .system })
    func theFontIsThere(font: TextFont) throws {
        let made = try #require(BundledFonts.font(font, points: 17, weight: 400))
        #expect(CTFontGetSize(made) == 17)
        for text in ["Größe", "Où ça", "Español", "Türkçe ğış İ"] {
            #expect(Self.families(text, made) == [CTFontCopyFamilyName(made) as String], "\(font): \(text)")
        }
        let licence = ["inter": "inter", "readable": "atkinson-hyperlegible-next", "book": "literata", "dyslexic": "opendyslexic"][font.rawValue]!
        #expect(Bundle.main.url(forResource: "LICENSE-\(licence)-OFL", withExtension: "txt") != nil)
    }

    /// Persian and Arabic have no letters in these fonts: the system's take their place
    @Test(arguments: TextFont.allCases.filter { $0 != .system })
    func persianKeepsItsOwnLetters(font: TextFont) throws {
        let made = try #require(BundledFonts.font(font, points: 17, weight: 400))
        #expect(!Self.families("\u{633}\u{644}\u{627}\u{645}", made).contains(CTFontCopyFamilyName(made) as String))
    }

    /// the families of the fonts a line of text is laid out in, as iOS draws it
    static func families(_ text: String, _ font: CTFont) -> Set<String> {
        let line = CTLineCreateWithAttributedString(NSAttributedString(string: text, attributes: [.font: font]))
        let runs = CTLineGetGlyphRuns(line) as! [CTRun]
        return Set(runs.map { run in
            let attributes = CTRunGetAttributes(run) as NSDictionary
            return CTFontCopyFamilyName(attributes[kCTFontAttributeName] as! CTFont) as String
        })
    }

    private func width(_ font: CTFont) -> Double {
        let line = CTLineCreateWithAttributedString(NSAttributedString(string: "Hello world", attributes: [.font: font]))
        return CTLineGetTypographicBounds(line, nil, nil, nil)
    }

    /// bold comes from the weight axis of the variable fonts (OpenDyslexic has one weight only)
    @Test(arguments: [TextFont.inter, .readable, .book])
    func boldIsBolder(font: TextFont) throws {
        let regular = try #require(BundledFonts.font(font, points: 17, weight: 400))
        let bold = try #require(BundledFonts.font(font, points: 17, weight: 700))
        #expect(width(bold) > width(regular))
    }

    /// the bundled fonts are upright only: italic is the same font, slanted
    @Test(arguments: TextFont.allCases.filter { $0 != .system })
    func italicIsSlanted(font: TextFont) throws {
        let upright = try #require(BundledFonts.font(font, points: 17, weight: 400))
        let italic = try #require(BundledFonts.font(font, points: 17, weight: 400, italic: true))
        #expect(CTFontGetMatrix(upright).c == 0)
        #expect(abs(CTFontGetMatrix(italic).c - tan(12 * .pi / 180)) < 0.001)
        #expect(CTFontCopyFamilyName(italic) as String == CTFontCopyFamilyName(upright) as String)
    }

    @Test func boldAndItalicRunsOnlyForBundledFonts() {
        #expect(TextFont.system.run(.body, bold: true, italic: true, size: .large) == nil)
        #expect(TextFont.inter.run(.body, bold: false, italic: false, size: .large) == nil)
        #expect(TextFont.inter.run(.body, bold: true, italic: false, size: .large) != nil)
        #expect(TextFont.book.run(.body, bold: false, italic: true, size: .large) != nil)
    }

    /// "For dyslexia" is for Latin text: right-to-left text and the Arabic, Persian, Chinese and Japanese app keep the
    /// system font (its letters, its narrow spaces and its bold)
    @Test func dyslexiaLeavesOtherScriptsToTheSystem() {
        #expect(TextFont.dyslexic.used(in: .leftToRight, language: "en") == .dyslexic)
        #expect(TextFont.dyslexic.used(in: .rightToLeft, language: "en") == .system)
        for language in ["fa", "ar", "zh", "ja"] {
            #expect(TextFont.dyslexic.used(in: .leftToRight, language: language) == .system, "\(language)")
        }
        // the other fonts have narrow spaces and weights: they stay
        #expect(TextFont.book.used(in: .rightToLeft, language: "fa") == .book)
        #expect(TextFont.inter.used(in: .leftToRight, language: "ja") == .inter)
    }

    /// How far the letters lean, drawn as the chat draws an italic run (MarkdownView.inline): the middle of the ink in
    /// the top rows minus the middle in the bottom rows, in points. About 0 when upright.
    private func lean(_ font: TextFont, italic: Bool) throws -> Double {
        let text = MarkdownView.inline(italic ? "*lllll*" : "lllll", direction: .ltr, inner: nil,
                                       runs: InlineRuns(font: font, size: .large))
        let renderer = ImageRenderer(content: text.font(font.font(.body, size: .large)).foregroundStyle(.black).padding(4).background(.white)
            .environment(\.textFont, font))
        renderer.scale = 4
        let image = try #require(renderer.cgImage)
        let (w, h) = (image.width, image.height)
        var pixels = [UInt8](repeating: 0, count: w * h * 4)
        let context = try #require(CGContext(data: &pixels, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                                             space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue))
        context.draw(image, in: CGRect(x: 0, y: 0, width: w, height: h))
        // the rows with ink
        var rows: [(Int, Double)] = []
        for y in 0..<h {
            var sum = 0.0, count = 0.0
            for x in 0..<w where pixels[(y * w + x) * 4] < 128 { sum += Double(x); count += 1 }
            if count > 0 { rows.append((y, sum / count)) }
        }
        try #require(rows.count > 8)
        let third = rows.count / 3
        let top = rows.prefix(third).map(\.1).reduce(0, +) / Double(third)
        let bottom = rows.suffix(third).map(\.1).reduce(0, +) / Double(third)
        return (top - bottom) / renderer.scale
    }

    /// italic in an answer leans, in every bundled font (the variable ones lost the slant on the way to SwiftUI)
    @Test(arguments: TextFont.allCases.filter { $0 != .system })
    func italicLeansInTheChat(font: TextFont) throws {
        let upright = try lean(font, italic: false), italic = try lean(font, italic: true)
        #expect(abs(upright) < 0.5, "\(font) upright: \(upright)")
        #expect(abs(italic) > 1, "\(font) italic: \(italic)")
    }
}
