import SwiftUI
import WidgetKit

@main
struct StarkLLMWidgets: WidgetBundle {
    var body: some Widget { DeadlinesWidget() }
}

/// The next open deadlines, as the app last read them from the PC. No network here.
struct DeadlinesWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: WidgetData.kind, provider: Provider()) { entry in
            DeadlinesWidgetView(data: entry.data, now: entry.date)
                .containerBackground(Color(.systemBackground), for: .widget)
                .widgetURL(WidgetData.openDeadlines)
        }
        .configurationDisplayName("widget_name")
        .description("widget_description")
        .supportedFamilies([.systemSmall, .systemMedium])
    }
}

struct Entry: TimelineEntry {
    let date: Date
    let data: WidgetData?
}

/// The app reloads the widget when its data changes; by itself only the day changes: one entry just after each coming midnight
struct Provider: TimelineProvider {
    func placeholder(in context: Context) -> Entry { Entry(date: .now, data: nil) }

    func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) {
        completion(Entry(date: .now, data: WidgetFile.shared.read()))
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        let data = WidgetFile.shared.read()
        let entries = WidgetData.entryDates(from: .now).map { Entry(date: $0, data: data) }
        completion(Timeline(entries: entries, policy: .atEnd))
    }
}

struct DeadlinesWidgetView: View {
    let data: WidgetData?
    /// the day the widget is drawn for
    let now: Date
    @Environment(\.widgetFamily) private var family

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Label("nav_deadlines", systemImage: "calendar").font(.footnote.bold()).foregroundStyle(AppTheme.widgetAccent).lineLimit(1)
            if let data, data.count > 0 {
                if let items = data.items(on: now) {
                    let most = family == .systemSmall ? 2 : WidgetData.shown
                    // larger text: fewer deadlines, and none that is cut off
                    ViewThatFits(in: .vertical) {
                        list(items.prefix(most), calendar: data.calendar)
                        list(items.prefix(most - 1), calendar: data.calendar)
                        list(items.prefix(1), calendar: data.calendar)
                    }
                } else {
                    Text(verbatim: String.localizedStringWithFormat(NSLocalizedString("widget_locked", comment: ""), data.count))
                        .font(.callout)
                }
            } else {
                Text(data == nil ? "pair_title" : "no_deadlines").font(.callout).foregroundStyle(Brand.quiet)
            }
            Spacer(minLength: 0)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        // a widget does not grow with its text
        .dynamicTypeSize(...DynamicTypeSize.xxLarge)
    }

    /// its pieces are isolated (Deadline.shownTitle): in Arabic and Persian a right-to-left mark in front sets the line's
    /// direction, as the app's `L.line` does
    static func line(_ what: String) -> String {
        let language = Bundle.main.preferredLocalizations.first.map { String($0.prefix { $0 != "-" }) } ?? ""
        return ["ar", "fa"].contains(language) ? "\u{200F}" + what : what
    }

    private func list(_ items: ArraySlice<WidgetData.Item>, calendar: String?) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            ForEach(items) { item in
                VStack(alignment: .leading, spacing: 0) {
                    HStack(spacing: 5) {
                        if item.urgent { Circle().fill(.red).frame(width: 6, height: 6).accessibilityHidden(true) }
                        Text(verbatim: Dates.show(item.date, calendar: .of(calendar))).font(.caption.bold()).lineLimit(1).minimumScaleFactor(0.8)
                            .accessibilityLabel(Text(verbatim: Dates.spoken(item.date, calendar: .of(calendar))))
                    }
                    Text(verbatim: Self.line(item.what)).font(.caption2).foregroundStyle(Brand.quiet).lineLimit(2)
                }
                // not readable while the device is locked, when the user hides sensitive content there
                .privacySensitive()
                .accessibilityElement(children: .combine)
            }
        }
    }
}
