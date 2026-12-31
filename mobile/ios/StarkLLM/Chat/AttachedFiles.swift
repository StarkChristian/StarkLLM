import SwiftUI

/// The documents attached in this chat, which go with its next question: one chip each above the question field, until
/// the answer came (as in the Android app)
struct AttachedFiles: View {
    let documents: [FreshUploads.Document]

    private var named: [FreshUploads.Document] { documents.filter { !$0.name.isEmpty } }

    var body: some View {
        if !named.isEmpty {
            ScrollView(.horizontal) {
                HStack(spacing: 8) { ForEach(named) { chip(L.fileName($0.name)) } }
            }
            .scrollIndicators(.hidden)
            .scrollBounceBehavior(.basedOnSize, axes: .horizontal)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private func chip(_ name: String) -> some View {
        HStack(spacing: 6) {
            Image(systemName: "doc.text").foregroundStyle(Brand.quiet)
            // the end of a file's name tells it apart from the others as much as its start
            Text(verbatim: name).lineLimit(1).truncationMode(.middle).frame(maxWidth: 240)
        }
        .appFont(.footnote)
        .padding(.horizontal, 12)
        .padding(.vertical, 6)
        .background(.themeCard, in: .capsule)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: L.format("attached_for_next", name)))
        .accessibilityIdentifier("attached_file")
    }
}
