import MessageUI
import StarkCore
import SwiftUI

/// An email to StarkLLM that the user sends with Apple's Mail. The app only fills it in: it is shown whole, can be
/// changed, and leaves the device only when the user taps Send there.
struct Letter: Identifiable, Equatable {
    static let address = "info@starkllm.com"
    /// the most of a question or an answer that goes into the email, in Unicode scalars
    static let maxText = 8000
    /// how soon StarkLLM replies at the latest
    static let replyDays = 14

    let id = UUID()
    var subject = ""
    var body = ""

    /// the contact line: only the address is filled in
    static var empty: Letter { Letter() }

    /// About a reported answer, in the format the Android app sends: the names of the lines and the reason are not
    /// translated, so it reads the same from every device. `question`: only when the user chose to include it.
    static func about(_ report: AnswerReport, answer: String, question: String?, version: String) -> Letter {
        var lines = ["reason: \(report.reason)"]
        if let note = report.note { lines.append("note: \(note)") }
        // trimmed before it is cut; an empty one has no line
        let asked = AnswerReport.cut((question ?? "").trimmingCharacters(in: .whitespacesAndNewlines), limit: maxText)
        if !asked.isEmpty { lines.append("question: \(asked)") }
        lines.append("answer: \(AnswerReport.cut(answer, limit: maxText))")
        lines.append("app: StarkLLM for iPhone \(version)")
        return Letter(subject: String(localized: "report_mail_subject"), body: lines.joined(separator: "\n"))
    }

    static func == (a: Letter, b: Letter) -> Bool { a.subject == b.subject && a.body == b.body }
}

/// What a tap on "Write to StarkLLM" or on the address does: the mail sheet, or without a mail account the address to copy
@MainActor
@Observable
final class MailDesk {
    /// the mail sheet that is open
    var letter: Letter?
    /// there is no mail account: the address is shown instead
    private(set) var noAccount = false
    /// the user sent the email
    private(set) var sent = false
    @ObservationIgnored private let canSend: @MainActor () -> Bool

    init(canSend: @escaping @MainActor () -> Bool = { MFMailComposeViewController.canSendMail() }) { self.canSend = canSend }

    func write(_ letter: Letter) {
        noAccount = !canSend()
        self.letter = noAccount ? nil : letter
    }

    func finished(sent: Bool) {
        letter = nil
        if sent { self.sent = true }
    }

    func copyAddress() {
        UIPasteboard.general.string = Letter.address
        AccessibilityNotification.Announcement(String(localized: "report_address_copied")).post()
    }
}

/// Apple's mail sheet
struct MailSheet: UIViewControllerRepresentable {
    let letter: Letter
    let finished: @MainActor (_ sent: Bool) -> Void

    func makeUIViewController(context: Context) -> MFMailComposeViewController {
        let mail = MFMailComposeViewController()
        mail.mailComposeDelegate = context.coordinator
        mail.setToRecipients([Letter.address])
        mail.setSubject(letter.subject)
        mail.setMessageBody(letter.body, isHTML: false)
        return mail
    }

    func updateUIViewController(_ mail: MFMailComposeViewController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(finished) }

    final class Coordinator: NSObject, MFMailComposeViewControllerDelegate {
        private let finished: @MainActor (Bool) -> Void
        init(_ finished: @escaping @MainActor (Bool) -> Void) { self.finished = finished }

        nonisolated func mailComposeController(_ controller: MFMailComposeViewController, didFinishWith result: MFMailComposeResult, error: Error?) {
            let sent = result == .sent
            let finished = finished
            MainActor.assumeIsolated { finished(sent) }
        }
    }
}

extension View {
    /// the mail sheet of a page that has a `MailDesk`
    func mail(_ desk: MailDesk, sent: @escaping @MainActor () -> Void = {}) -> some View {
        sheet(item: Binding(get: { desk.letter }, set: { desk.letter = $0 })) { letter in
            MailSheet(letter: letter) { done in
                desk.finished(sent: done)
                if done { sent() }
            }
            .ignoresSafeArea()
        }
    }
}

/// a list with a `MailDesk`: the address that comes in under a tap is scrolled into sight
struct ShowsAddress: ViewModifier {
    let desk: MailDesk

    func body(content: Content) -> some View {
        ScrollViewReader { scroll in
            content.onChange(of: desk.noAccount) { _, shown in
                guard shown else { return }
                Task {
                    try? await Task.sleep(for: .milliseconds(100))     // its row is laid out first
                    withAnimation { scroll.scrollTo(NoMailAccount.id, anchor: .bottom) }
                }
            }
        }
    }
}

/// "Questions, or a problem with an answer? Write to info@starkllm.com. ...": the address is a link to an email
struct ContactLine: View {
    let desk: MailDesk

    var body: some View {
        Text(Self.text)
            .appFont(.footnote).foregroundStyle(Brand.quiet)
            .environment(\.openURL, OpenURLAction { _ in
                desk.write(.empty)
                return .handled
            })
            .accessibilityIdentifier("contact_text")
            // larger, the address has no room on one line of an iPhone and is broken with a hyphen
            .textSizeLimit(...DynamicTypeSize.accessibility3)
    }

    static var text: AttributedString {
        var text = AttributedString(L.format("contact_text", Letter.address, Letter.replyDays))
        if let address = text.range(of: Letter.address) {
            text[address].link = URL(string: "mailto:" + Letter.address)
            text[address].underlineStyle = .single
        }
        return text
    }
}

/// Without a mail account: the address to read, select and copy
struct NoMailAccount: View {
    static let id = "no_mail_account"
    let desk: MailDesk
    @State private var copied = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("report_no_mail").appFont(.footnote)
            // on one line: broken with a hyphen it would be read as another address
            Text(verbatim: Letter.address).appFont(.body, weight: .semibold).textSelection(.enabled)
                .lineLimit(1).minimumScaleFactor(0.5)
                .environment(\.layoutDirection, .leftToRight)
                .accessibilityIdentifier("report_address")
            Button {
                desk.copyAddress()
                copied = true
            } label: {
                Label(copied ? "report_address_copied" : "report_copy_address", systemImage: copied ? "checkmark" : "doc.on.doc")
                    .frame(minHeight: 44)
            }
            // in a row of a list a plain button would take every tap on the row
            .buttonStyle(.borderless)
            .accessibilityIdentifier("report_copy_address")
            .task(id: copied) {
                guard copied, (try? await Task.sleep(for: .seconds(2))) != nil else { return }
                copied = false
            }
        }
        .id(Self.id)
    }
}
