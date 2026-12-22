import Foundation

/// Texts the PC sends (a sender, a file name, an amount, a model name) put into a line of the app. In a right-to-left
/// line "63,40 EUR" would read "EUR 63,40" and the dot of "letter.pdf." would go to the other end: each such piece is
/// isolated (FSI ... PDI, unseen and not spoken), so it keeps the order of its own first letter whatever is around it.
public enum Bidi {
    public static let fsi = "\u{2068}", pdi = "\u{2069}"

    /// the text laid out by itself, in the direction of its first letter
    public static func isolated(_ text: String) -> String {
        text.isEmpty ? text : fsi + text + pdi
    }

    /// the pieces in a row, each isolated
    public static func joined(_ parts: [String], separator: String = " · ") -> String {
        parts.map(isolated).joined(separator: separator)
    }

    /// A quotation: “...” around a left-to-right one, «...» around a right-to-left one, the whole isolated, so the marks
    /// stay at its two ends in a line of either direction
    public static func quoted(_ text: String) -> String {
        isolated(AnswerDirection.firstStrong(text) == .rtl ? "\u{00AB}\(text)\u{00BB}" : "\u{201C}\(text)\u{201D}")
    }

    /// the text without direction marks and isolates (to compare or to copy)
    public static func plain(_ text: String) -> String {
        String(String.UnicodeScalarView(text.unicodeScalars.filter { !marks.contains($0.value) }))
    }

    static let marks: Set<UInt32> = [0x200E, 0x200F, 0x2066, 0x2067, 0x2068, 0x2069]
}
