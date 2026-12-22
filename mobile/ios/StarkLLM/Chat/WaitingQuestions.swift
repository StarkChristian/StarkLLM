import StarkCore
import SwiftUI

/// A waiting question the PC has answered meanwhile: Home offers to open its chat
struct Answered: Identifiable, Equatable {
    let id: String
    let workspace: Workspace
    let chatID: Int
    let question: String
    /// how its answer stands on the PC
    var ending = AnswerEnding.whole

    var state: LocalizedStringKey {
        switch ending {
        case .whole: "queue_answered"
        case .writing: "answer_writing"
        case .stopped: "answer_stopped"
        case .failed: "answer_failed"
        case .incomplete: "answer_incomplete"
        }
    }
}

/// On Home: the questions that wait for the PC, and the ones it answered meanwhile
struct WaitingSection: View {
    @Bindable var pc: PCModel
    let open: (ChatModel) -> Void

    var body: some View {
        if !pc.waiting.isEmpty || !pc.answered.isEmpty {
            Section {
                ForEach(pc.answered) { a in
                    HStack {
                        Button {
                            pc.answered.removeAll { $0.id == a.id }
                            open(pc.open(ChatSummary(id: a.chatID, title: a.question), in: a.workspace))
                        } label: {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(verbatim: a.question).lineLimit(2).foregroundStyle(Color.primary)
                                (Text(a.state) + Text(verbatim: " · ") + Text("queue_open")).appFont(.footnote)
                            }
                            .multilineTextAlignment(.leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        }
                        Button { pc.answered.removeAll { $0.id == a.id } } label: { Image(systemName: "xmark").frame(width: 44, height: 44) }
                            .tint(Brand.quiet)
                            .accessibilityLabel(Text("close"))
                    }
                    .buttonStyle(.borderless)
                }
                ForEach(pc.waiting) { WaitingRow(pc: pc, question: $0, showsWorkspace: true) }
            } header: {
                QuietText("queue_title")
            } footer: {
                if !pc.waiting.isEmpty { QuietText("queue_hint_ios") }
            }
        }
    }
}

/// One waiting question with its state and Cancel
struct WaitingRow: View {
    @Bindable var pc: PCModel
    let question: QueuedQuestion
    var showsWorkspace = false
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        // large text needs the whole width
        let layout = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading)) : AnyLayout(HStackLayout())
        layout {
            VStack(alignment: .leading, spacing: 2) {
                Text(verbatim: question.text).lines(3)
                Text(verbatim: status).appFont(.footnote).foregroundStyle(question.failed ? Brand.red : Brand.quiet)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .accessibilityElement(children: .combine)
            HStack { buttons }
        }
    }

    @ViewBuilder
    private var buttons: some View {
        if question.failed {
            Button { pc.sendAgain(question.id) } label: { Image(systemName: "arrow.clockwise").frame(width: 44, height: 44) }
                .buttonStyle(.borderless)
                .accessibilityLabel(Text("queue_send_again"))
        }
        if pc.queueSending == question.id {
            ProgressView().frame(width: 44, height: 44)
        } else {
            Button { pc.cancelWaiting(question.id) } label: { Image(systemName: "xmark").frame(width: 44, height: 44) }
                .buttonStyle(.borderless)
                .tint(Brand.quiet)
                .accessibilityLabel(Text("queue_cancel"))
                .accessibilityIdentifier("waiting_cancel")
        }
    }

    private var status: String {
        let state = String(localized: pc.queueSending == question.id ? "queue_sending" : question.failed ? (question.interrupted == false ? "queue_failed" : "queue_interrupted") : "queue_waiting")
        return showsWorkspace && !question.workspaceName.isEmpty ? L.line("\(Bidi.isolated(L.workspaceName(question.workspaceName))) · \(state)") : state
    }
}

/// In a chat: its waiting questions, above the field
struct WaitingInChat: View {
    @Bindable var pc: PCModel
    let chat: ChatModel

    var body: some View {
        ForEach(pc.waiting.filter(chat.shows)) { q in
            WaitingRow(pc: pc, question: q)
                .padding(.leading, 12)
                .padding(.vertical, 8)     // the text stood on the edge of the card
                .background(.themeCard, in: .rect(cornerRadius: 12))
        }
    }
}
