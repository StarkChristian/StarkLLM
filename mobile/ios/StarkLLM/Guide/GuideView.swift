import SwiftUI

/// "Help & guide" (the Android app's GuideScreen): Lucy and eight topics; a tap opens one. Works without a PC too.
struct GuideView: View {
    @State private var open: Topic? = .connect
    @Environment(\.dynamicTypeSize) private var size

    enum Topic: String, CaseIterable, Identifiable {
        case connect, ask, add, dictate, deadlines, pcs, privacy, trouble
        var id: String { rawValue }

        /// a String: in a LocalizedStringKey the name put in would stay a placeholder, and the key would be shown
        var titleKey: String { self == .pcs ? "help_pcs_title_ios" : "help_\(rawValue)_title" }
        /// lines that start with "• "; only dictating is said in the same words as on Android
        var textKey: String { self == .dictate ? "help_dictate" : "help_\(rawValue)_ios" }
        var lines: [String] { GuideView.lines(NSLocalizedString(textKey, comment: "")) }

        var symbol: String {
            switch self {
            case .connect: "qrcode.viewfinder"
            case .ask: "bubble.left"
            case .add: "doc.badge.plus"
            case .dictate: "mic"
            case .deadlines: "calendar"
            case .pcs: "desktopcomputer"
            case .privacy: "lock.shield"
            case .trouble: "questionmark.circle"
            }
        }
    }

    /// the lines of a topic without their list marks; the direction mark at the start of a line stays
    nonisolated static func lines(_ text: String) -> [String] {
        text.split(separator: "\n").map { $0.replacingOccurrences(of: "• ", with: "") }
    }

    var body: some View {
        List {
            Group {
                Section {
                    // with very large text Lucy stands above: beside her the words have too little width
                    let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 10)) : AnyLayout(HStackLayout(spacing: 14))
                    layout {
                        Brand.lucy.resizable().scaledToFit().frame(width: 64, height: 64).accessibilityHidden(true)
                        Text("help_hello")
                    }
                }
                Section {
                    ForEach(Topic.allCases) { topic in
                        DisclosureGroup(isExpanded: Binding(get: { open == topic }, set: { open = $0 ? topic : nil })) {
                            VStack(alignment: .leading, spacing: 10) {
                                ForEach(topic.lines, id: \.self) { line in
                                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                                        Text(verbatim: "•").foregroundStyle(.tint).accessibilityHidden(true)
                                        Text(verbatim: line).fixedSize(horizontal: false, vertical: true)
                                    }
                                }
                            }
                            .appFont(.callout)
                            .padding(.vertical, 6)
                        } label: {
                            Label(LocalizedStringKey(topic.titleKey), systemImage: topic.symbol).appFont(.headline)
                        }
                        .accessibilityIdentifier("help_" + topic.rawValue)
                    }
                }
            }
            .themedRows()
        }
        .labelStyle(RowLabelStyle())
        .navigationTitle(Text("nav_guide"))
        .modifier(TitleSize())
    }
}
