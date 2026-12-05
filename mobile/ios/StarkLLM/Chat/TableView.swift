import StarkCore
import SwiftUI

/// A table of an answer: wider than the screen it is moved sideways, in the direction of its language
struct TableView: View {
    let header: [String]
    let columns: [ColumnSide]
    let rows: [[String]]
    @ScaledMetric(relativeTo: .callout) private var widest = 200.0

    var body: some View {
        ScrollView(.horizontal) {
            Grid(alignment: .topLeading, horizontalSpacing: 0, verticalSpacing: 0) {
                GridRow {
                    ForEach(header.indices, id: \.self) { c in
                        cell(header[c]).fontWeight(.semibold).gridColumnAlignment(Self.alignment(columns[c]))
                            .accessibilityAddTraits(.isHeader)
                    }
                }
                ForEach(rows.indices, id: \.self) { r in
                    Divider().gridCellUnsizedAxes(.horizontal)
                    GridRow {
                        ForEach(header.indices, id: \.self) { c in
                            cell(rows[r][c]).accessibilityLabel(Text(verbatim: Self.spoken(header[c], rows[r][c])))
                                // an empty cell is nothing to stop at
                                .accessibilityHidden(rows[r][c].isEmpty)
                        }
                    }
                }
            }
            .font(.callout)
            // the box as wide as the table, so the lines between the rows reach its edges
            .background(Color(.secondarySystemBackground), in: .rect(cornerRadius: 8))
        }
    }

    private func cell(_ text: String) -> some View {
        AtMost(width: min(widest, 280)) { MarkdownView.inline(text) }.padding(.horizontal, 10).padding(.vertical, 7)
    }

    /// VoiceOver: a cell with the name of its column
    static func spoken(_ header: String, _ cell: String) -> String {
        func plain(_ s: String) -> String { parseInline(s).map(\.text).joined() }
        return header.isEmpty ? plain(cell) : "\(plain(header)): \(plain(cell))"
    }

    static func alignment(_ column: ColumnSide) -> HorizontalAlignment {
        switch column {
        case .start: .leading
        case .center: .center
        case .end: .trailing
        }
    }
}

/// As wide as its text, at most so wide; then the text takes more lines
private struct AtMost: SwiftUI.Layout {
    let width: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        subviews.first?.sizeThatFits(Self.proposal(subviews, width)) ?? .zero
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        subviews.first?.place(at: bounds.origin, proposal: Self.proposal(subviews, width))
    }

    private static func proposal(_ subviews: Subviews, _ width: CGFloat) -> ProposedViewSize {
        let ideal = subviews.first?.sizeThatFits(.unspecified).width ?? 0
        return ProposedViewSize(width: min(ideal, width), height: nil)
    }
}
