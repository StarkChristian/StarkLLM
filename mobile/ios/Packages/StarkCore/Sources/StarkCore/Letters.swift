import Foundation

/// The warning a new document gets, from the PC's flags: a possible scam first, then a hidden note to AI assistants.
/// nil says only that the PC sent no flag: not that the letter was checked or is genuine. (Android: `Letters.kt`)
public enum LetterWarning: Equatable, Sendable { case scam, check }

/// The kinds of letters the PC knows (facts_service.py TYPES); another kind of a newer PC is not named
public let letterKinds: Set<String> = [
    "debt_collection", "reminder", "fine", "tax_notice", "payslip", "termination", "statement", "invoice", "job_offer",
    "contract", "invitation", "medical", "price_change", "rent_increase", "payment_notice", "notice", "insurance",
    "prize", "message",
]

extension RecentDocument {
    public var warning: LetterWarning? { suspicious ? .scam : aiNote ? .check : nil }

    /// "sender · kind · amount" as the PC read them. The amount is the letter's own, else that of one of its deadlines; a
    /// suspicious letter shows none: it is what the scam asks for. The file name only when the PC found neither sender nor
    /// kind (a photo, a note, a letter not read yet). `kind` is the kind already in the app's language, or nil;
    /// the amount is written as in `locale` (`Amounts`).
    public func summary(kind: String?, deadlines: [Deadline], locale: Locale = .current) -> String {
        func clean(_ s: String?) -> String? {
            let t = s?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
            return t.isEmpty ? nil : t
        }
        let written = suspicious ? nil : clean(askedAmount) ?? clean(letterAmount) ?? clean(deadlines.first {
            $0.filename == filename && clean($0.amount) != nil
                && (workspaceID == nil || $0.workspaceID == nil || $0.workspaceID == workspaceID)
        }?.amount)
        let amount = written.map { Amounts.shown($0, locale: locale) }
        let sender = clean(sender)
        // each piece isolated (Bidi): an amount or a Latin name keeps its order in a right-to-left line
        if sender == nil && kind == nil { return Bidi.joined([clean(filename), amount].compactMap { $0 }) }
        return Bidi.joined([sender, kind, amount].compactMap { $0 })
    }
}
