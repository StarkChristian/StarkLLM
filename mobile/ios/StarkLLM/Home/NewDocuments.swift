import StarkCore
import SwiftUI

/// On Home: the newest documents as the PC read them, with the PC's warnings. A document without a warning looks neutral:
/// no mark says that it was checked.
struct NewDocumentsSection: View {
    let pc: PCModel
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        let recent = Array((pc.home?.recent ?? []).prefix(2))
        if !recent.isEmpty || pc.inboxCount != nil {
            Section {
                ForEach(recent) { doc in
                    VStack(alignment: .leading, spacing: 6) {
                        if let warning = doc.warning { WarningTag(warning: warning) }
                        Label {
                            Text(verbatim: L.line(L.fileName(doc.summary(kind: Self.kind(doc.letterKind), deadlines: pc.deadlines ?? [])))).lines(2)
                        } icon: {
                            Image(systemName: "doc.text").foregroundStyle(Brand.quiet)
                        }
                    }
                    .accessibilityElement(children: .combine)
                }
            } header: {
                // with very large text under each other: beside the count a long word is broken anywhere
                let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
                layout {
                    QuietText("recent_documents")
                    if let n = pc.inboxCount, n > 0 {
                        if !size.isAccessibilitySize { Spacer() }
                        Text(L.format("inbox_new_ios", n)).font(.footnote).foregroundStyle(Brand.quiet)
                    }
                }
            }
        }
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
        .font(.footnote)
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
