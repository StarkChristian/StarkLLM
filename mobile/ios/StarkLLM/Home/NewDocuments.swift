import StarkCore
import SwiftUI

/// On Home: the newest documents as the PC read them, with the PC's warnings. A document without a warning looks neutral:
/// no mark says that it was checked.
struct NewDocumentsSection: View {
    let pc: PCModel
    /// the heading leads to all of them
    let all: () -> Void

    var body: some View {
        let recent = Array((pc.home?.recent ?? []).prefix(2))
        if !recent.isEmpty || pc.inboxCount != nil {
            Section {
                ForEach(recent) { DocumentRow(document: $0, deadlines: pc.deadlines ?? []) }
            } header: {
                Button(action: all) {
                    HStack(spacing: 6) {
                        Text("recent_documents")
                        Spacer()
                        if let n = pc.inboxCount, n > 0 { Text(n, format: .number) }
                        Image(systemName: "chevron.forward").appFont(.footnote).accessibilityHidden(true)
                    }
                    .foregroundStyle(Brand.quiet)
                    .frame(minHeight: 44)
                    .contentShape(.rect)
                }
                .buttonStyle(.plain)
                .accessibilityElement(children: .combine)
                .accessibilityIdentifier("today_documents")
            }
        }
    }
}

/// A document the PC read, in one sentence, with the PC's warning above it
struct DocumentRow: View {
    let document: RecentDocument
    let deadlines: [Deadline]
    /// on the page of all documents: where it lies, and the whole sentence
    var full = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if let warning = document.warning { WarningTag(warning: warning) }
            Label {
                VStack(alignment: .leading, spacing: 2) {
                    let text = Text(verbatim: L.line(L.fileName(document.summary(kind: Self.kind(document.letterKind), deadlines: deadlines))))
                    if full { text.fixedSize(horizontal: false, vertical: true) } else { text.lines(2) }
                    if full, let place = document.workspace, !place.isEmpty {
                        Text(verbatim: L.workspaceName(place)).appFont(.footnote).foregroundStyle(Brand.quiet)
                    }
                }
            } icon: {
                Image(systemName: "doc.text").foregroundStyle(Brand.quiet)
            }
        }
        .accessibilityElement(children: .combine)
    }

    /// the kind in the app's language; nil for a kind the app does not know
    static func kind(_ kind: String?) -> String? {
        guard let kind, letterKinds.contains(kind) else { return nil }
        return String(localized: String.LocalizationValue("kind_" + kind))
    }
}

/// The PC's warning: red "Possible scam" (the only red tag), or a calm, neutral "Check before paying" for a letter with a
/// hidden note to AI. VoiceOver reads the full explanation.
struct WarningTag: View {
    let warning: LetterWarning

    var body: some View {
        let scam = warning == .scam
        HStack(spacing: 5) {
            Image(systemName: scam ? "exclamationmark.triangle.fill" : "info.circle").accessibilityHidden(true)
            Text(LocalizedStringKey(Self.title(warning))).fontWeight(scam ? .semibold : .regular)
        }
        .appFont(.footnote)
        .foregroundStyle(scam ? Brand.red : Brand.quiet)
        .padding(.horizontal, 8)
        .padding(.vertical, 3)
        .background(scam ? Color.red.opacity(0.12) : Color(.tertiarySystemFill), in: .rect(cornerRadius: 8))
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(LocalizedStringKey(Self.hint(warning))))
    }

    static func title(_ w: LetterWarning) -> String { w == .scam ? "tag_scam" : "tag_check" }
    static func hint(_ w: LetterWarning) -> String { w == .scam ? "tag_scam_hint" : "tag_check_hint" }
}
