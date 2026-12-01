import Foundation

/// Texts with placeholders. The catalog's keys are the Android names and their values carry `%1$@` (Android's `%1$s`),
/// so the text is looked up by its key first and then filled in.
enum L {
    /// the language of the app, as a code the PC knows
    static var language: String? { Bundle.main.preferredLocalizations.first.map { String($0.prefix { $0 != "-" }) } }

    /// A line that may start with a Latin name ("letter.pdf · ..."): in Arabic and Persian it would be laid out left to
    /// right, so a right-to-left mark goes in front.
    static func line(_ text: String) -> String {
        ["ar", "fa"].contains(language ?? "") ? "\u{200F}" + text : text
    }

    /// between the parts of a list
    static var comma: String { ["ar", "fa"].contains(language ?? "") ? "\u{060C} " : ["zh", "ja"].contains(language ?? "") ? "\u{3001}" : ", " }

    static func format(_ key: String.LocalizationValue, _ args: any CVarArg...) -> String {
        String(format: String(localized: key), locale: .current, arguments: args)
    }
}
