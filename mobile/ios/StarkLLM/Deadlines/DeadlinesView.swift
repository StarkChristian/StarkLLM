import StarkCore
import SwiftUI

/// The deadlines the PC read from the letters: overdue, today, this week, later, done (the Android app's DeadlinesScreen)
struct DeadlinesView: View {
    @Bindable var pc: PCModel
    @State private var toCalendar: Deadline?

    var body: some View {
        List {
            Group {
                if let all = pc.deadlines {
                    if pc.deadlinesKept { QuietText("deadlines_kept_ios") }
                    let groups = groupedDeadlines(all)
                    if groups.isEmpty { Text("no_deadlines").foregroundStyle(Brand.quiet) }
                    ForEach(groups, id: \.state) { group in
                        Section {
                            ForEach(group.deadlines) { d in
                                DeadlineCard(deadline: d, canChange: pc.canSend, toCalendar: { toCalendar = d }) {
                                    Task { await pc.setDone(d, !d.done) }
                                }
                            }
                        } header: {
                            QuietText(LocalizedStringKey("state_" + group.state))
                        }
                    }
                } else {
                    Text(pc.connectionText).foregroundStyle(Brand.quiet)
                }
                Section {} footer: { QuietText("deadlines_hint") }
            }
            .themedRows()
        }
        .labelStyle(RowLabelStyle())
        .refreshable { await pc.loadDeadlines() }
        .navigationTitle(Text("nav_deadlines"))
        .modifier(TitleSize())
        .modifier(NoticeAtBottom(pc: pc))
        .onAppear { Task { await pc.loadDeadlines() } }
        .sheet(item: $toCalendar) { d in
            CalendarEditor(deadline: d) { toCalendar = nil }.ignoresSafeArea()
        }
    }
}

private struct DeadlineCard: View {
    let deadline: Deadline
    let canChange: Bool
    let toCalendar: () -> Void
    let toggle: () -> Void
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            VStack(alignment: .leading, spacing: 4) {
                DeadlineWhen(deadline: deadline)
                if !deadline.what.isEmpty { Text(verbatim: L.line(deadline.what)).fixedSize(horizontal: false, vertical: true) }
                if !deadline.text.isEmpty {
                    Text(verbatim: deadline.text).appFont(.footnote).foregroundStyle(Brand.quiet)
                        // the whole sentence: the row would otherwise cut it
                        .fixedSize(horizontal: false, vertical: true)
                }
                if let file = deadline.filename {
                    Label(L.fileName(file), systemImage: "doc.text").labelStyle(.titleAndIcon).appFont(.caption).foregroundStyle(Brand.quiet).lines(1)
                }
            }
            .accessibilityElement(children: .combine)
            // beside each other when both fit on one line, else under each other (long words, large text)
            Group {
                if size.isAccessibilitySize {
                    // here each button takes the whole width: side by side on an iPad one was cut
                    VStack(alignment: .leading, spacing: 6) { actions }
                } else {
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 12) { actions.lineLimit(1) }
                        VStack(alignment: .leading, spacing: 6) { actions }
                    }
                }
            }
            .appFont(.footnote)
            .buttonStyle(.bordered)
            .modifier(ButtonShape())
        }
        .padding(.vertical, 4)
    }

    @ViewBuilder
    private var actions: some View {
        if !deadline.done, deadline.day != nil {
            button("add_to_calendar", image: "calendar.badge.plus", action: toCalendar)
        }
        if canChange {
            button(deadline.done ? "reopen" : "mark_done", image: deadline.done ? "arrow.uturn.backward" : "checkmark", action: toggle)
        }
    }

    /// no Label: in a list its icon takes a column of its own
    private func button(_ title: LocalizedStringKey, image: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 6) {
                Image(systemName: image).accessibilityHidden(true)
                // violet on its own light violet is only 4 to 1
                Text(title).foregroundStyle(Color.primary).multilineTextAlignment(.leading).frame(maxWidth: size.isAccessibilitySize ? .infinity : nil, alignment: .leading)
            }
            .frame(minHeight: 30)       // with the button's own edge 44
        }
        // VoiceOver: which of the many
        .accessibilityLabel(Text(title) + Text(verbatim: ", " + deadline.eventTitle))
    }
}

/// The date and how urgent it is, in its colour
struct DeadlineWhen: View {
    let deadline: Deadline
    /// read here, so the date changes at once when the user chooses another calendar
    @AppStorage(CalendarChoice.key) private var calendar = CalendarChoice.auto.rawValue
    @Environment(\.dynamicTypeSize) private var size
    @ScaledMetric(relativeTo: .body) private var dot = 8.0

    var body: some View {
        let relative = deadline.relativeText
        let date = Dates.deadline(deadline.date, calendar: .of(calendar))
        HStack(alignment: .firstTextBaseline, spacing: 8) {
            Circle().fill(color).frame(width: min(dot, 12), height: min(dot, 12)).accessibilityHidden(true)
            if size.isAccessibilitySize {
                // a date without a space is not broken in two
                VStack(alignment: .leading) {
                    // the letter's own date gets a line of its own
                    ForEach(Dates.lines(date), id: \.self) { line in
                        Text(verbatim: line).bold().lineLimit(Dates.breaks(line) ? nil : 1).minimumScaleFactor(0.6)
                    }
                    if !relative.isEmpty { Text(verbatim: relative).bold().foregroundStyle(color) }
                }
                .fixedSize(horizontal: false, vertical: true)
            } else {
                (Text(verbatim: date).bold() + Text(verbatim: relative.isEmpty ? "" : " · \(relative)").foregroundColor(color).bold())
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text(verbatim: [Dates.spoken(deadline.date, calendar: .of(calendar)), relative].filter { !$0.isEmpty }.joined(separator: ", ")))
    }

    /// overdue red, this week amber, later neutral
    private var color: Color {
        switch deadline.urgency {
        case .overdue: Brand.red
        case .thisWeek: Brand.amber
        case .later, .done: Brand.quiet
        }
    }
}
