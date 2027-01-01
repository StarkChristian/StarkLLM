import StarkCore
import SwiftUI

/// "Report" beside Copy, under every answer the PC has saved
struct ReportButton: View {
    let reported: Bool
    let open: () -> Void

    var body: some View {
        Button(action: open) {
            Label {
                Text(reported ? "report_reported" : "report_answer")
            } icon: {
                Image(systemName: reported ? "flag.fill" : "flag").foregroundStyle(reported ? Brand.red : Brand.quiet)
            }
            .appFont(.footnote).frame(minHeight: 44)
        }
        .tint(Brand.quiet)
        .accessibilityIdentifier("report")
    }
}

/// "Report this answer": the reason and a note are kept on the PC with the answer. Only after that the user can also write
/// to StarkLLM, with Apple's Mail.
struct ReportSheet: View {
    let chat: ChatModel
    let pc: PCModel
    let line: ChatLine
    @State private var reason: String?
    @State private var note: String
    @State private var busy = false
    /// the report the PC has now: the second page
    @State private var done: AnswerReport?
    /// off each time: the question goes into the email only when the user says so
    @State private var withQuestion = false
    @State private var desk: MailDesk
    @Environment(\.dismiss) private var dismiss
    @Environment(\.layoutDirection) private var appDirection
    @Environment(\.dynamicTypeSize) private var size

    /// `done` and `desk` are given only by tests
    init(chat: ChatModel, pc: PCModel, line: ChatLine, done: AnswerReport? = nil, desk: MailDesk = MailDesk()) {
        (self.chat, self.pc, self.line) = (chat, pc, line)
        _reason = State(initialValue: line.report?.reason)
        _note = State(initialValue: line.report?.note ?? "")
        _done = State(initialValue: done)
        _desk = State(initialValue: desk)
    }

    var body: some View {
        NavigationStack {
            List {
                // not in the bar: between its two buttons a small iPhone cut "Diese Antwort melden" and left the Ukrainian out
                Section {} header: {
                    Text("report_title").appFont(.title3, weight: .bold).foregroundStyle(Color.primary).textCase(nil)
                        .accessibilityAddTraits(.isHeader).accessibilityIdentifier("report_title")
                }
                if let done { thanks(done) } else { choose }
                Section { ContactLine(desk: desk) }.themedRows()
                if desk.noAccount { Section { NoMailAccount(desk: desk) }.themedRows() }
            }
            .labelStyle(RowLabelStyle())
            // the second page starts at its top, wherever the first was scrolled to
            .id(done == nil)
            .modifier(ShowsAddress(desk: desk))
            .themedScreen()
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                if done == nil {
                    ToolbarItem(placement: .cancellationAction) { Button("cancel") { dismiss() } }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("report_answer") { if let reason { send(AnswerReport(reason: reason, note: note)) } }
                            .disabled(reason == nil || busy)
                            .accessibilityIdentifier("report_send")
                    }
                } else {
                    ToolbarItem(placement: .confirmationAction) { Button("close") { dismiss() }.accessibilityIdentifier("report_close") }
                }
            }
        }
        .mail(desk) { pc.info = String(localized: "report_mail_sent") }
        // with very large text the half sheet has room for the quoted answer only
        .presentationDetents(size.isAccessibilitySize ? [.large] : [.medium, .large])
    }

    @ViewBuilder private var choose: some View {
        if let notice = pc.notice {
            Section { Label(notice, systemImage: "exclamationmark.circle").appFont(.footnote).foregroundStyle(Brand.red) }.themedRows()
        }
        Section { quote }.themedRows()
        Section {
            ForEach(AnswerReport.reasons, id: \.self) { one in
                Button { reason = one } label: {
                    HStack {
                        Text(LocalizedStringKey("report_" + one)).foregroundStyle(Color.primary).multilineTextAlignment(.leading)
                        Spacer(minLength: 8)
                        if reason == one { Image(systemName: "checkmark").foregroundStyle(.tint).accessibilityHidden(true) }
                    }
                    .frame(minHeight: 44).contentShape(.rect)
                }
                .accessibilityAddTraits(reason == one ? .isSelected : [])
                .accessibilityIdentifier("report_" + one)
            }
        }
        .themedRows()
        Section {
            TextField("report_note", text: Binding(get: { note }, set: { note = AnswerReport.cut($0) }), axis: .vertical)
                .lineLimit(2...4)
                .frame(minHeight: 44)
                .accessibilityIdentifier("report_note")
        } footer: {
            // only here: "nothing is sent anywhere else" is not said beside "Write to StarkLLM"
            QuietText("report_where").accessibilityIdentifier("report_where")
        }
        .themedRows()
        if line.reported {
            Section {
                Button("report_undo", role: .destructive) { send(nil) }.disabled(busy).frame(minHeight: 44)
                    .accessibilityIdentifier("report_undo")
            }
            .themedRows()
        }
    }

    @ViewBuilder private func thanks(_ report: AnswerReport) -> some View {
        Section { Label("report_marked", systemImage: "checkmark.circle").accessibilityIdentifier("report_marked") }.themedRows()
        Section {
            Toggle("report_send_question", isOn: $withQuestion).accessibilityIdentifier("report_send_question")
            Button { desk.write(letter(report)) } label: { Label("report_write", systemImage: "envelope").frame(minHeight: 44) }
                .accessibilityIdentifier("report_write")
        } footer: {
            QuietText(desk.sent ? "report_mail_sent" : "report_write_hint").accessibilityIdentifier("report_write_hint")
        }
        .themedRows()
    }

    private func letter(_ report: AnswerReport) -> Letter {
        .about(report, answer: line.text, question: withQuestion ? chat.question(of: line) : nil, version: SettingsView.version)
    }

    /// in the direction of its own text, as the answer itself
    private var quote: some View {
        let words = parseMarkdown(line.text).map(AnswerLayout.plainText).filter { !$0.isEmpty }.joined(separator: "\n")
        let dir = AnswerDirection.block(words, answer: appDirection == .rightToLeft ? .rtl : .ltr).direction
        return Text(verbatim: AnswerLayout.isolated(words, block: dir))
            .appFont(.callout).foregroundStyle(Brand.quiet).lineLimit(6)
            .frame(maxWidth: .infinity, alignment: .leading)
            .environment(\.layoutDirection, dir.layout)
            .accessibilityIdentifier("report_quote")
    }

    private func send(_ report: AnswerReport?) {
        busy = true
        Task {
            let result = await chat.report(line, report)
            busy = false
            switch result {
            case .done where report != nil: done = report
            case .done:
                pc.info = String(localized: "report_taken_back")
                dismiss()
            // the chat says why
            case .pcCannot, .gone: dismiss()
            // the reason and the note stay, the sheet says what went wrong
            case nil: break
            }
        }
    }
}
