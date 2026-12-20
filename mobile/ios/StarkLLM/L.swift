import Foundation
import StarkCore

/// Texts with placeholders. The catalog's keys are the Android names and their values carry `%1$@` (Android's `%1$s`),
/// so the text is looked up by its key first and then filled in.
enum L {
    /// the language of the app, as a code the PC knows
    static var language: String? { Bundle.main.preferredLocalizations.first.map { String($0.prefix { $0 != "-" }) } }

    /// The languages set on this phone (Settings > General > Language & Region), as codes: "fa,de,en". For dictation, until
    /// the user chose their languages on the PC. Not the keyboards: Apple allows reading those only for stated reasons.
    static func phoneLanguages(_ preferred: [String] = Locale.preferredLanguages) -> String {
        var codes: [String] = []
        for code in preferred.compactMap({ Locale.Language(identifier: $0).languageCode?.identifier }) where !codes.contains(code) {
            codes.append(code)
        }
        return codes.prefix(12).joined(separator: ",")
    }

    /// A line that may start with a Latin name ("letter.pdf · ..."): in Arabic and Persian it would be laid out left to
    /// right, so a right-to-left mark goes in front.
    static func line(_ text: String) -> String {
        ["ar", "fa"].contains(language ?? "") ? "\u{200F}" + text : text
    }

    /// addresses in a text: each left to right by itself, so a list of them keeps its order in Arabic and Persian too
    static func addresses(_ list: [String], language: String? = language) -> String {
        guard ["ar", "fa"].contains(language ?? "") else { return list.joined(separator: ", ") }
        // the mark in front: iOS lays an inserted text out in the direction of its first letter, and here there is none
        return "\u{200F}" + list.map { "\u{2066}\($0)\u{2069}" }.joined(separator: "\u{060C} ")
    }

    /// the title of a chat as it is shown: one the PC gave ("New Chat") in the language of the app
    static func chatTitle(_ title: String) -> String {
        if GivenNames.isGiven(title: title) { return String(localized: "new_chat") }
        return GivenNames.isPicture(title: title) ? String(localized: "src_photo") : title
    }

    /// the name of a workspace as it is shown: one the PC gave ("Workspace 3", "My documents") in the language of the app
    static func workspaceName(_ name: String) -> String {
        if GivenNames.isMyDocuments(name) { return String(localized: "my_documents") }
        return GivenNames.workspaceNumber(name).map { format("workspace_numbered", number($0)) } ?? name
    }

    /// A file name to show: after an Arabic letter the numbers of a date would be laid out in reverse order
    /// ("01-12-2026" for "2026-12-01"), so a left-to-right mark goes in front of them. The file keeps its name.
    static func fileName(_ name: String) -> String {
        name.replacing(#/([\x{0620}-\x{064A}\x{0671}-\x{06D3}][-_.]+)([0-9\x{06F0}-\x{06F9}])/#) { "\($0.1)\u{200E}\($0.2)" }
    }

    /// a text with its addresses in brackets, without them
    static func withoutAddresses(_ text: String) -> String {
        text.replacing(#/\s*[(\x{FF08}]%1\$@[)\x{FF09}]/#, with: "")
    }

    /// a number the PC sent as text, in the digits of the app's language
    static func number(_ text: String, locale: Locale = .current) -> String {
        Int(text).map { $0.formatted(.number.grouping(.never).locale(locale)) } ?? text
    }

    /// The text of `key` filled in. Every text put in is isolated (`Bidi`): a Latin name, a file name or an amount keeps
    /// its own order in an Arabic or Persian sentence, and the sentence around it keeps its order too.
    static func format(_ key: String.LocalizationValue, _ args: any CVarArg...) -> String {
        String(format: String(localized: key), locale: .current, arguments: args.map { ($0 as? String).map(Bidi.isolated) ?? $0 })
    }
}
