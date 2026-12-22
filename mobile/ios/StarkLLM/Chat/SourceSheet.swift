import StarkCore
import SwiftUI

/// What an answer was written from (on the PC: "Sources of this answer"): each document with its place and the passages
/// word for word. A PC that sends no passages leaves the names; nothing is claimed about passages then.
struct SourceSheet: View {
    let sources: AnswerSources
    /// the document that was tapped: the sheet opens at it
    let first: Int
    @Environment(\.dismiss) private var dismiss
    @Environment(\.layoutDirection) private var appDirection
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        NavigationStack {
            ScrollViewReader { list in
                List {
                    ForEach(sources.documents) { document in
                        Section {
                            Label(AnswerView.readable(document.name), systemImage: "doc.text").appFont(.headline)
                                .accessibilityAddTraits(.isHeader)
                                .id(document.id)
                            ForEach(document.passages, id: \.self) { passage($0) }
                        } header: {
                            if document.id == sources.documents.first?.id, sources.hasPassages || sources.fromPicture {
                                VStack(alignment: .leading, spacing: 8) {
                                    if sources.hasPassages { Text("sources_hint").appFont(.subheadline).foregroundStyle(Brand.quiet) }
                                    if sources.fromPicture { PhotoCheckNote() }
                                }
                                .textCase(nil).padding(.bottom, 6)
                            }
                        }
                        .themedRows()
                    }
                }
                .labelStyle(RowLabelStyle())
                .onAppear { if first != sources.documents.first?.id { list.scrollTo(first, anchor: .top) } }
            }
            .themedScreen()
            .navigationTitle(Text("sources_title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button("close") { dismiss() } } }
        }
        // with very large text the half sheet has room for the hint only
        .presentationDetents(size.isAccessibilitySize ? [.large] : [.medium, .large])
    }

    /// in the direction of its own text: a German letter reads from the left in a Persian app
    private func passage(_ text: String) -> some View {
        let dir = AnswerDirection.block(text, answer: appDirection == .rightToLeft ? .rtl : .ltr).direction
        return Text(verbatim: AnswerLayout.isolated(text, block: dir))
            .appFont(.callout)
            .textSelection(.enabled)
            .frame(maxWidth: .infinity, alignment: .leading)
            .environment(\.layoutDirection, dir.layout)
            .accessibilityIdentifier("passage")
    }
}
