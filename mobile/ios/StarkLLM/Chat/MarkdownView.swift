import StarkCore
import SwiftUI

/// An answer's Markdown as text (the Android app's `ui/Markdown.kt`), in the direction of its own language
struct MarkdownView: View {
    let text: String
    @Environment(\.layoutDirection) private var appDirection

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            ForEach(Array(parseMarkdown(text).enumerated()), id: \.offset) { _, block in
                view(of: block)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .environment(\.layoutDirection, Self.direction(of: text, app: appDirection))
        .textSelection(.enabled)
    }

    /// text without any letter (a number, a date) keeps the direction of the app
    static func direction(of text: String, app: LayoutDirection) -> LayoutDirection {
        guard text.unicodeScalars.contains(where: { $0.properties.isAlphabetic }) else { return app }
        return readsRightToLeft(text) ? .rightToLeft : .leftToRight
    }

    @ViewBuilder
    private func view(of block: MarkdownBlock) -> some View {
        switch block {
        case .heading(let level, let text):
            Self.inline(text).font(level <= 2 ? .headline : .subheadline.bold()).padding(.top, 4)
                .accessibilityAddTraits(.isHeader)
        case .paragraph(let text):
            Self.inline(text)
        case .item(let marker, let text, let depth):
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(verbatim: marker).foregroundStyle(Brand.violet).accessibilityHidden(marker == "\u{2022}")
                Self.inline(text)
            }
            // VoiceOver: a number and its text are one
            .accessibilityElement(children: .combine)
            .padding(.leading, CGFloat(min(depth, 6)) * 16)
        case .code(let text):
            ScrollView(.horizontal) {
                Text(verbatim: text).font(.callout.monospaced()).padding(10)
            }
            .background(Color(.secondarySystemBackground), in: .rect(cornerRadius: 8))
            .environment(\.layoutDirection, .leftToRight)
        case .quote(let text):
            HStack(spacing: 10) {
                RoundedRectangle(cornerRadius: 1.5).fill(.secondary).frame(width: 3)
                Self.inline(text).italic()
            }
            .fixedSize(horizontal: false, vertical: true)
        case .table(let header, let columns, let rows):
            TableView(header: header, columns: columns, rows: rows)
        case .rule:
            Divider()
        }
    }

    static func inline(_ text: String) -> Text {
        var out = AttributedString()
        for span in parseInline(text) {
            var piece = AttributedString(span.text)
            var intent: InlinePresentationIntent = []
            if span.bold { intent.insert(.stronglyEmphasized) }
            if span.italic { intent.insert(.emphasized) }
            if span.code { intent.insert(.code) }
            if !intent.isEmpty { piece.inlinePresentationIntent = intent }
            out += piece
        }
        return Text(out)
    }
}
