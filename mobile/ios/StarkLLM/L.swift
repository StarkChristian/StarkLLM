import Foundation

/// Texts with placeholders. The catalog's keys are the Android names and their values carry `%1$@` (Android's `%1$s`),
/// so the text is looked up by its key first and then filled in.
enum L {
    static func format(_ key: String.LocalizationValue, _ args: any CVarArg...) -> String {
        String(format: String(localized: key), locale: .current, arguments: args)
    }
}
