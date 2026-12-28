import Foundation

/// An amount the PC read from a letter ("1,800 CNY" from a Chinese letter, "4.200 TRY" from a Turkish one) in the app's
/// language: "1.800 CNY" and "4.200 TRY" in German, "1,800 CNY" and "4,200 TRY" in English. The PC sends the number as the
/// letter writes it and its currency code; its value is read with the PC's own rule (dates_service.parse_number), so the
/// app shows the value the PC counts with. The sentence the amount stands in is still shown word for word. (Android: `Amounts.kt`)
public enum Amounts {
    /// currencies with three decimals: "12.500 KWD" is twelve and a half (locale_rules.THREE_DECIMALS)
    static let threeDecimals: Set<String> = ["KWD", "BHD", "OMR", "JOD", "TND", "LYD"]

    /// `text` with the grouping and the decimal sign of the language of `locale`, cents only when the letter writes them,
    /// the currency code after a no-break space. The digits stay Latin in every language: an amount is text from a letter.
    /// Text that is not "number CODE", or a number that cannot be read, is shown as written.
    ///
    /// Only the language counts, as on Android and on the PC, not the region of the phone (`Locale.current` has both): iOS
    /// writes German with the region USA as "1,800", which reads as 1.8 in German.
    public static func shown(_ text: String, locale: Locale = .current) -> String {
        guard let m = text.wholeMatch(of: #/\s*([0-9][0-9.,\s'\x{2019}]*(?:[.,][-\x{2013}\x{2014}]+)?)\s([A-Z]{3})\s*/#) else { return text }
        let number = m.1.trimmingCharacters(in: .whitespacesAndNewlines), code = String(m.2)
        guard let value = value(number, code: code) else { return text }
        let three = threeDecimals.contains(code)
        var whole = Decimal(), exact = value
        NSDecimalRound(&whole, &exact, 0, .plain)
        let digits = if value != whole { three ? 3 : 2 } else if !three, number.contains(#/[.,][0-9]{2}$/#) { 2 } else { 0 }
        var latin = Locale.Components(languageCode: locale.language.languageCode, script: locale.language.script)
        latin.numberingSystem = Locale.NumberingSystem("latn")
        return value.formatted(.number.precision(.fractionLength(digits)).locale(Locale(components: latin))) + "\u{00A0}" + code
    }

    /// "1.234,56", "1,234.56", "1 234,56", "1'234.50", "412,-" as 1234.56; nil: it cannot be read
    static func value(_ written: String, code: String) -> Decimal? {
        let three = threeDecimals.contains(code)
        let s = written.replacing(#/[.,][-\x{2013}\x{2014}]+$/#, with: three ? "" : ",00").replacing(#/[\s'\x{2019}]/#, with: "")
        let separators = s.filter { $0 == "." || $0 == "," }
        var plain = s.filter { $0 != "." && $0 != "," }
        if let last = separators.last {
            let parts = s.split(omittingEmptySubsequences: false) { $0 == "." || $0 == "," }
            let end = parts[parts.count - 1]
            let decimal: Bool
            if Set(separators).count == 2 {
                // 1.234,56 and 1,234.56: the last one is the decimal sign, and there is only one of it
                guard separators.filter({ $0 == last }).count == 1 else { return nil }
                decimal = true
            } else if separators.count > 1 {
                decimal = false // 1,234,567: thousands
            } else if three {
                // "12,500 KWD" is twelve and a half or twelve thousand five hundred: the letter does not say
                if end.count == 3, last == ",", parts[0].count <= 3, parts[0].contains(where: { $0 != "0" }) { return nil }
                decimal = true
            } else {
                decimal = end.count != 3 || parts[0] == "0" || parts[0] == "00" // 1.234: thousands; 12,5 and 0,500: decimals
            }
            if decimal {
                guard !end.isEmpty else { return nil }
                plain.insert(".", at: plain.index(plain.endIndex, offsetBy: -end.count))
            }
        }
        guard plain.wholeMatch(of: #/[0-9]+(?:\.[0-9]+)?/#) != nil,
              var exact = Decimal(string: plain, locale: Locale(identifier: "en_US_POSIX")) else { return nil }
        var rounded = Decimal()
        NSDecimalRound(&rounded, &exact, three ? 3 : 2, .bankers)
        return rounded
    }
}
