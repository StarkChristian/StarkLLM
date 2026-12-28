import Foundation
@testable import StarkCore
import Testing

/// Amounts of letters in the app's language (the cases of Android's AmountsTest.kt)
struct AmountsTests {
    private let german = Locale(identifier: "de_DE"), british = Locale(identifier: "en_GB")

    private func shown(_ text: String, _ locale: Locale) -> String {
        Amounts.shown(text, locale: locale).replacingOccurrences(of: "\u{00A0}", with: "_")
    }

    @Test func aChineseAndATurkishAmountLookAlikeInOneList() {
        #expect(shown("1,800 CNY", german) == "1.800_CNY" && shown("4.200 TRY", german) == "4.200_TRY")
        #expect(shown("1,800 CNY", british) == "1,800_CNY" && shown("4.200 TRY", british) == "4,200_TRY")
    }

    @Test(arguments: [
        ("52,40 EUR", "52,40_EUR", "52.40_EUR"), ("63.40 GBP", "63,40_GBP", "63.40_GBP"),
        ("1.234.567,89 EUR", "1.234.567,89_EUR", "1,234,567.89_EUR"), ("1 234,56 EUR", "1.234,56_EUR", "1,234.56_EUR"),
        ("1\u{202F}234,56\u{00A0}EUR", "1.234,56_EUR", "1,234.56_EUR"), ("1'234.50 CHF", "1.234,50_CHF", "1,234.50_CHF"),
        ("100,00 EUR", "100,00_EUR", "100.00_EUR"), ("412,- EUR", "412_EUR", "412_EUR"), ("12,5 EUR", "12,50_EUR", "12.50_EUR"),
    ])
    func centsOnlyWhenTheLetterWritesThem(written: String, de: String, en: String) {
        #expect(shown(written, german) == de && shown(written, british) == en)
    }

    /// German with the region USA would be "1,800" for iOS, which reads as 1.8 in German
    @Test(arguments: ["de_US", "de_GB", "de_CH", "de_DE@rg=uszzzz", "de"])
    func theRegionOfThePhoneChangesNoAmount(german: String) {
        let locale = Locale(identifier: german)
        #expect(shown("1,800 CNY", locale) == "1.800_CNY" && shown("1,234.56 USD", locale) == "1.234,56_USD")
        #expect(shown("4.200 TRY", Locale(identifier: "en_DE")) == "4,200_TRY" && shown("1.234,56 EUR", Locale(identifier: "en_DE")) == "1,234.56_EUR")
    }

    @Test func threeDecimalCurrenciesKeepTheirRule() {
        #expect(shown("12.500 KWD", british) == "12.500_KWD" && shown("12.500 KWD", german) == "12,500_KWD")
        #expect(shown("1,250.500 KWD", german) == "1.250,500_KWD")
        #expect(shown("12,500 KWD", british) == "12,500 KWD", "the letter does not say which: as written")
    }

    @Test(arguments: ["fa_IR", "ar_EG", "ar"])
    func theDigitsStayLatin(language: String) {
        let text = Amounts.shown("1,800 CNY", locale: Locale(identifier: language))
        #expect(text.filter { $0.isNumber } == "1800" && text.hasSuffix("\u{00A0}CNY"), "\(text)")
    }

    @Test(arguments: ["142,37 \u{20AC}", "12,00", "ca. EUR", "", "1,234.567.89 EUR", "12 eur", "EUR 12,00"])
    func otherTextIsShownAsWritten(text: String) {
        #expect(Amounts.shown(text, locale: british) == text)
    }

    @Test func theValueIsThePcs() {
        func value(_ text: String, _ code: String) -> String? { Amounts.value(text, code: code).map { "\($0)" } }
        #expect(value("1,800", "CNY") == "1800" && value("12,5", "EUR") == "12.5" && value("0,500", "EUR") == "0.5")
        #expect(value("1,234,567", "USD") == "1234567" && value("1,250.500", "KWD") == "1250.5" && value("1,250,500", "KWD") == "1250500")
    }
}
