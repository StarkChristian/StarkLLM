import StarkCore
import SwiftUI

/// An answer's Markdown as text (the Android app's `ui/Markdown.kt`). Directions as on the desktop
/// (frontend/src/utils/answerBidi.js, StarkCore `AnswerLayout`): every paragraph, heading, list item and quote reads in
/// its own direction, a list in the direction of most of its items, a table of most of its cells, and inside a block the runs of the other
/// direction ("Windows 11" in Persian, a Persian quotation in English) are isolated.
struct MarkdownView: View {
    let text: String
    @Environment(\.layoutDirection) private var appDirection

    var body: some View {
        let ui: TextDirection = appDirection == .rightToLeft ? .rtl : .ltr
        let (answer, blocks) = AnswerLayout.layout(parseMarkdown(text), ui: ui)
        VStack(alignment: .leading, spacing: 8) {
            ForEach(Array(blocks.enumerated()), id: \.offset) { _, block in
                view(of: block)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .environment(\.layoutDirection, (block.list ?? block.direction).layout)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .environment(\.layoutDirection, answer.layout)
        .textSelection(.enabled)
    }

    @ViewBuilder
    private func view(of laid: LaidOutBlock) -> some View {
        switch laid.block {
        case .heading(let level, let text):
            Self.inline(text, laid).font(level <= 2 ? .headline : .subheadline.bold()).padding(.top, 4)
                .accessibilityAddTraits(.isHeader)
        case .paragraph(let text):
            Self.inline(text, laid)
        case .item(let marker, let text, let depth):
            HStack(alignment: .firstTextBaseline, spacing: 8) {
                Text(verbatim: marker).foregroundStyle(Brand.violet).accessibilityHidden(marker == "\u{2022}")
                // an item that reads the other way than its list: its text keeps its own direction beside the marker
                Self.inline(text, laid)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .environment(\.layoutDirection, laid.direction.layout)
            }
            // VoiceOver: a number and its text are one
            .accessibilityElement(children: .combine)
            .padding(.leading, CGFloat(min(depth, 6)) * 16)
        case .code(let text):
            ScrollView(.horizontal) {
                Text(verbatim: AnswerLayout.isolatedCode(text)).font(.callout.monospaced()).padding(10)
            }
            .background(Color(.secondarySystemBackground), in: .rect(cornerRadius: 8))
            .environment(\.layoutDirection, .leftToRight)
        case .quote(let text):
            HStack(spacing: 10) {
                RoundedRectangle(cornerRadius: 1.5).fill(.secondary).frame(width: 3)
                Self.inline(text, laid).italic()
            }
            .fixedSize(horizontal: false, vertical: true)
        case .table(let header, let columns, let rows):
            TableView(header: header, columns: columns, rows: rows, cells: laid.cells)
        case .rule:
            Divider()
        }
    }

    /// a block's text with its styles, its runs of the other direction isolated
    static func inline(_ text: String, _ laid: LaidOutBlock) -> Text {
        inline(text, direction: laid.direction, inner: laid.inner)
    }

    /// the text of a block (or a table cell) of the direction `direction`
    static func inline(_ text: String, direction: TextDirection, inner: TextDirection?) -> Text {
        let dir = inner ?? direction
        var out = AttributedString()
        if let inner { out += AttributedString(inner == .rtl ? AnswerLayout.rli : AnswerLayout.lri) }
        for span in parseInline(text) {
            // inline code is left to right everywhere
            var piece = AttributedString(span.code ? AnswerLayout.wrapped(AnswerLayout.isolatedCode(span.text), .ltr)
                                                   : AnswerLayout.isolated(span.text, block: dir))
            var intent: InlinePresentationIntent = []
            if span.bold { intent.insert(.stronglyEmphasized) }
            if span.italic { intent.insert(.emphasized) }
            if span.code { intent.insert(.code) }
            if !intent.isEmpty { piece.inlinePresentationIntent = intent }
            out += piece
        }
        if inner != nil { out += AttributedString(AnswerLayout.pdi) }
        return Text(out)
    }
}

extension TextDirection {
    var layout: LayoutDirection { self == .rtl ? .rightToLeft : .leftToRight }
}
