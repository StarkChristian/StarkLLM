import StarkCore
import SwiftUI

/// One chat: the questions and answers, and the question field
struct ChatView: View {
    @Bindable var model: ChatModel
    @Bindable var pc: PCModel
    /// a new chat in the same workspace, in place of this one (one tap from every chat)
    var newChat: ((Workspace) -> Void)?
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.verticalSizeClass) private var height
    @Environment(\.dynamicTypeSize) private var size
    /// the end is shown as an answer grows, until the user scrolls up to read
    @State private var follows = true
    /// given only to draw the chat with a dictation that was written down
    @State var dictation = DictationModel()
    /// the answer that is being reported; here and not in its row, which goes when the PC cannot be reached any more
    @State private var reporting: Reporting?
    private struct Reporting: Identifiable { let id: Int, line: ChatLine }

    var body: some View {
        ScrollViewReader { scroll in
            ScrollView {
                // lazy: a chat of hundreds of messages is not laid out as a whole
                LazyVStack(alignment: .leading, spacing: 18) {
                    if model.lines.isEmpty {
                        if model.loading { ProgressView().frame(maxWidth: .infinity) } else if model.chatID == nil { emptyChat }
                    }
                    let photoRows = AnswerSources.photoCheckRows(model.lines)
                    ForEach(Array(model.lines.enumerated()), id: \.offset) { i, line in
                        Group {
                            if line.isQuestion { QuestionView(line: line) } else {
                                AnswerView(line: line, stopping: model.stopping && i == model.lines.count - 1, photoCheck: photoRows.contains(i),
                                           report: model.offersReport(line) ? { pc.notice = nil; reporting = line.id.map { Reporting(id: $0, line: line) } } : nil)
                            }
                        }
                        .id(i)
                    }
                    if cardsInPage {
                        VStack(spacing: 8) {
                            NoticeCard(pc: pc, inPage: true).background(.themeCard, in: .rect(cornerRadius: 12))
                            UploadCard(pc: pc)
                            WaitingInChat(pc: pc, chat: model)
                            AttachedFiles(documents: model.fresh.documents)
                            LanguageOffer(dictation: dictation, pc: pc, text: $model.input)
                        }
                        .id("cards")
                    }
                    Color.clear.frame(height: 1).id("end").onAppear { follows = true }
                }
                .padding(16)
                .frame(maxWidth: Layout.readableWidth)
                .frame(maxWidth: .infinity)
            }
            .scrollDismissesKeyboard(.interactively)
            // what is far away was not laid out yet, so the first jump can end too early
            .task(id: model.lines.count) {
                follows = true
                for wait in [0, 60, 200] {
                    guard (try? await Task.sleep(for: .milliseconds(wait))) != nil else { return }
                    toEnd(scroll)
                }
            }
            .simultaneousGesture(DragGesture(minimumDistance: 12).onChanged { if $0.translation.height > 0 { follows = false } })
            .onChange(of: model.lines.last?.text) { if follows { toEnd(scroll) } }
            // said above the field with usual text, so it is always seen; here it has to come into sight
            .onChange(of: [pc.notice, pc.info, pc.upload?.name, waitsHere ? "waits" : nil, model.fresh.documents.last?.name, dictation.offer?.id]) {
                guard cardsInPage else { return }
                Task {
                    for wait in [60, 300] {
                        try? await Task.sleep(for: .milliseconds(wait))
                        toEnd(scroll)
                    }
                }
            }
            // the device was turned: a chat that showed its end shows it again, once the new width is laid out
            .onChange(of: height) {
                guard follows else { return }
                Task {
                    for wait in [60, 300] {
                        try? await Task.sleep(for: .milliseconds(wait))
                        toEnd(scroll)
                    }
                }
            }
        }
        .safeAreaInset(edge: .bottom) {
            VStack(spacing: 8) {
                if !size.isAccessibilitySize {
                    NoticeCard(pc: pc)
                    UploadCard(pc: pc)
                    WaitingInChat(pc: pc, chat: model)
                    AttachedFiles(documents: model.fresh.documents)
                }
                if switchesAtField { SearchSwitches(pc: pc) }
                InputBar(pc: pc, workspace: model.workspace, text: $model.input, answering: model.isAnswering, stopping: model.stopping,
                         typesAtOnce: model.chatID == nil && model.lines.isEmpty, chat: model, send: { model.send() }, stop: model.stop, dictation: dictation)
            }
            .bottomBar()
        }
        .navigationTitle(L.chatTitle(model.title))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            // between four buttons of a small iPhone the system cuts "Nouvelle conversation": on two lines it is whole
            if model.title.isEmpty {
                ToolbarItem(placement: .principal) {
                    Text("new_chat").appFont(.headline).lineLimit(2).multilineTextAlignment(.center).minimumScaleFactor(0.7)
                        // the bar offers the height of one line only
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityAddTraits(.isHeader)
                }
            }
            if let newChat {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("new_chat", systemImage: "square.and.pencil") { newChat(model.workspace) }
                        .disabled(model.lines.isEmpty && !model.waits)
                        .accessibilityIdentifier("new_chat_in_chat")
                }
            }
            AskOptions(pc: pc, withSwitches: !switchesAtField)
        }
        .menuButton()
        .sheet(item: $reporting) { ReportSheet(chat: model, pc: pc, line: $0.line) }
        .task { await model.appear() }
        .onAppear { pc.shownChat = model }
        .onDisappear {
            if pc.shownChat === model { pc.shownChat = nil }
            model.leave()
        }
        // the line changes quietly: VoiceOver is told that Stop was noted
        .onChange(of: model.stopping) { _, on in
            if on, model.isWriting { AccessibilityNotification.Announcement(String(localized: "answer_stopping")).post() }
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active { Task { await model.recover() } } else if phase == .background { model.leave() }
        }
    }

    /// a low screen and very large text have no room for the switches above the field: there they are in the menu of the model
    private var switchesAtField: Bool { height != .compact && !size.isAccessibilitySize }

    private var waitsHere: Bool { model.waits }

    /// With very large text the notice, the upload, a waiting question, the attached documents and the languages of a dictation
    /// stand after the last message: above the field they pushed the field itself behind the keyboard of a small iPhone.
    private var cardsInPage: Bool {
        size.isAccessibilitySize && (pc.notice != nil || pc.info != nil || pc.upload != nil || waitsHere || dictation.offer != nil
                                       || model.fresh.documents.contains { !$0.name.isEmpty })
    }

    /// To the last message, not to the line under it: with only that line on the screen the lazy stack guesses the height
    /// of everything else, and a chat with large text on a low screen stayed empty.
    private func toEnd(_ scroll: ScrollViewProxy) {
        if cardsInPage { scroll.scrollTo("cards", anchor: .bottom) } else if model.lines.isEmpty { scroll.scrollTo("end", anchor: .bottom) } else { scroll.scrollTo(model.lines.count - 1, anchor: .bottom) }
    }

    private var emptyChat: some View {
        VStack(spacing: 10) {
            Brand.logo.resizable().scaledToFit().frame(width: 72, height: 72).accessibilityHidden(true)
            Text("empty_chat_hint").foregroundStyle(Brand.quiet).multilineTextAlignment(.center).padding(.bottom, 8)
            Suggestions { model.input = $0; model.send() }
        }
        .frame(maxWidth: .infinity)
        .padding(.top, 24)
    }
}

/// Three questions to start with
struct Suggestions: View {
    let ask: (String) -> Void

    var body: some View {
        ForEach(["suggestion_1", "suggestion_2", "suggestion_3"], id: \.self) { key in
            let text = String(localized: String.LocalizationValue(key))
            Button { ask(text) } label: {
                Text(text).multilineTextAlignment(.leading).frame(maxWidth: .infinity, alignment: .leading).padding(.vertical, 4)
            }
            .buttonStyle(.bordered)
            .modifier(ButtonShape())
            .tint(.primary)
        }
    }
}

private struct QuestionView: View {
    @Environment(\.appTheme) private var theme
    let line: ChatLine
    @Environment(\.layoutDirection) private var appDirection

    var body: some View {
        // its own direction, as a block of an answer: a Persian question that starts with "StarkLLM" stays right to left
        let dir = AnswerDirection.block(line.text, answer: appDirection == .rightToLeft ? .rtl : .ltr).direction
        Text(verbatim: AnswerLayout.isolated(line.text, block: dir))
            .environment(\.layoutDirection, dir.layout)
            .foregroundStyle(.white)
            .textSelection(.enabled)
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            // the light mode's violet in dark mode too: white text is readable on it
            .background { RoundedRectangle(cornerRadius: 18).fill(theme.fill) }
            .frame(maxWidth: .infinity, alignment: .trailing)
            .padding(.leading, 40)
    }
}

struct AnswerView: View {
    let line: ChatLine
    /// Stop was tapped; before the PC's first sign it can take a while until the answer ends
    var stopping = false
    /// the first answer of the chat with figures from a picture
    var photoCheck = false
    /// opens "Report this answer"; nil: the PC keeps no reports, or the answer is not saved yet
    var report: (() -> Void)?
    @Environment(\.dynamicTypeSize) private var size
    @State private var copied = false
    @State private var shownSource: ShownSource?
    private struct ShownSource: Identifiable { let id: Int }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if line.text.isEmpty && line.streaming {
                HStack(spacing: 10) {
                    ProgressView()
                    Text(stopping ? "answer_stopping" : "thinking").foregroundStyle(Brand.quiet)
                }
                .accessibilityElement(children: .combine)
            } else {
                MarkdownView(text: line.text)
                    .accessibilityElement(children: .contain)
                    .accessibilityValue(line.reported ? Text("report_reported") : Text(verbatim: ""))
                    .accessibilityIdentifier("answer")
            }
            if line.streaming && !line.text.isEmpty {
                HStack(spacing: 8) {
                    ProgressView().controlSize(.small)
                    Text(stopping ? "answer_stopping" : "answer_writing").appFont(.footnote).foregroundStyle(.secondary)
                }
                .accessibilityElement(children: .combine)
            }
            if line.stopped { Text("answer_stopped").appFont(.footnote).foregroundStyle(.secondary) }
            if line.incomplete { Text("answer_incomplete").appFont(.footnote).foregroundStyle(.secondary) }
            if line.failed { Text("answer_failed").appFont(.footnote).foregroundStyle(Brand.red) }
            if !line.sources.documents.isEmpty {
                VStack(alignment: .leading, spacing: 0) {
                    ForEach(line.sources.documents) { document in
                        Button { shownSource = ShownSource(id: document.id) } label: {
                            Label(Self.readable(document.name), systemImage: "doc.text")
                                .appFont(.footnote).foregroundStyle(Color.primary).multilineTextAlignment(.leading)
                                .padding(.horizontal, 8).padding(.vertical, 5)
                                .background(.themeCard, in: .rect(cornerRadius: 8))
                                .frame(minHeight: 44).contentShape(.rect)
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(Text(verbatim: Self.readable(document.name)))
                        .accessibilityIdentifier("source")
                    }
                }
                .sheet(item: $shownSource) { SourceSheet(sources: line.sources, first: $0.id) }
            }
            if photoCheck { PhotoCheckNote() }
            if !line.sources.unverifiedQuotes.isEmpty { UnverifiedQuotes(quotes: line.sources.unverifiedQuotes) }
            if !line.streaming && !line.text.isEmpty {
                // the largest text has no room for both in one line
                let row = size.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 0)) : AnyLayout(HStackLayout(spacing: 20))
                row {
                    Button {
                        UIPasteboard.general.string = line.text
                        copied = true
                    } label: {
                        Label(copied ? "copied" : "copy", systemImage: copied ? "checkmark" : "doc.on.doc").appFont(.footnote)
                            .frame(minHeight: 44)
                    }
                    .tint(Brand.quiet)
                    .task(id: copied) {
                        guard copied, (try? await Task.sleep(for: .seconds(2))) != nil else { return }
                        copied = false
                    }
                    if let report { ReportButton(reported: line.reported, open: report) }
                }
            }
        }
    }

    /// "letter.pdf · Page 2, read from the image"
    static func readable(_ name: String) -> String {
        let label = SourceLabel(name)
        let place: String? = switch label.place {
        case .page(let n): L.format("src_page", L.number(n))
        case .photo: String(localized: "src_photo")
        case .part(let n): L.format("src_part", L.number(n))
        case .time(let t): L.format("src_at_ios", t)
        case .slide(let n): L.format("src_slide", L.number(n))
        case .sheet(let name): L.format("src_sheet", Bidi.isolated(name))
        case .section(let name): L.format("src_section", Bidi.isolated(name))
        case .chapter(let name): L.format("src_chapter", Bidi.isolated(name))
        case .summary: String(localized: "src_summary")
        case .other(let text): text
        case nil: nil
        }
        let how: String? = switch label.how {
        case .ocr: String(localized: "src_ocr")
        case .vision: String(localized: "src_vision")
        case nil: nil
        }
        // the language's own list separator (the Arabic comma in Arabic and Persian)
        let detail = switch (place, how) {
        case let (place?, how?): L.format("src_detail", place, how)
        case let (place?, nil): place
        case let (nil, how?): how
        case (nil, nil): ""
        }
        let file = L.fileName(label.file)
        return detail.isEmpty ? file : L.line("\(Bidi.isolated(file)) · \(detail)")
    }
}

/// Figures read from a photo or a scan: under the first answer about it, and on the page with its sources
struct PhotoCheckNote: View {
    var body: some View {
        Label { Text("photo_check") } icon: { Image(systemName: "photo").accessibilityHidden(true) }
            .appFont(.footnote)
            .foregroundStyle(Brand.quiet)
            .accessibilityElement(children: .combine)
            .accessibilityIdentifier("photo_check")
    }
}

/// Quoted words the PC did not find in the documents
private struct UnverifiedQuotes: View {
    let quotes: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Label { Text("unverified_quotes") } icon: { Image(systemName: "exclamationmark.triangle.fill").accessibilityHidden(true) }
            ForEach(quotes, id: \.self) { Text(verbatim: Bidi.quoted($0)).italic() }
        }
        .accessibilityElement(children: .combine)
        .appFont(.footnote)
        .foregroundStyle(Brand.amber)
        .padding(10)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.orange.opacity(0.14), in: .rect(cornerRadius: 10))
    }
}

extension View {
    /// the bar at the bottom: it takes the taps beside its buttons, else they would reach the list behind it
    func bottomBar() -> some View {
        padding(.horizontal, 12)
            .padding(.vertical, 8)
            .frame(maxWidth: Layout.readableWidth)
            .frame(maxWidth: .infinity)
            .background {
                // opaque: large text of the page shone through behind the small text of the bar
                Rectangle().fill(ThemeBar(opacity: 1)).ignoresSafeArea(edges: [.bottom, .horizontal]).contentShape(.rect).onTapGesture {}.accessibilityHidden(true)
            }
    }
}

/// "Written down as English." with "Change to German" and "Keep", when the PC named another language
struct LanguageOffer: View {
    let dictation: DictationModel
    let pc: PCModel
    @Binding var text: String

    var body: some View {
        if let offer = dictation.offer {
            VStack(alignment: .leading, spacing: 6) {
                Text(L.format("dictation_written_as", DictationModel.name(of: offer.language ?? "")))
                    .appFont(.footnote).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
                // side by side while they fit, else one under the other, each read in full
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 8) { buttons(offer) }
                    VStack(alignment: .leading, spacing: 8) { buttons(offer) }
                }
                .appFont(.footnote)
                .buttonStyle(.bordered)
                .disabled(dictation.changing)
            }
            .padding(.horizontal, 12)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    @ViewBuilder private func buttons(_ offer: Transcription) -> some View {
        ForEach(offer.alternatives.prefix(2), id: \.self) { code in
            Button {
                dictation.change(to: code, pc: pc) { before, after in
                    text = Transcription.replaced(in: text, before: before, after: after)
                }
            } label: {
                Text(L.format("dictation_change_to", DictationModel.name(of: code))).fixedSize(horizontal: false, vertical: true)
            }
        }
        Button {
            dictation.keep()
        } label: {
            Text("dictation_keep").fixedSize(horizontal: false, vertical: true)
        }
    }
}

/// "You are talking to an AI": always in sight under the question field, in full. It is the law's note, so nothing hides or
/// cuts it; with very large text it grows less than the page, else the chat would have no room beside it.
struct AINote: View {
    @Environment(\.verticalSizeClass) private var height

    var body: some View {
        Text("ai_note")
            .appFont(.caption)
            .foregroundStyle(Brand.quiet)
            .multilineTextAlignment(.leading)
            .fixedSize(horizontal: false, vertical: true)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, 12)
            .dynamicTypeSize(...(height == .compact ? .large : .accessibility1))
            .accessibilityIdentifier("ai_note")
            .accessibilityShowsLargeContentViewer()
    }
}

/// The question field with Send, or Stop while the answer comes in
struct InputBar: View {
    @Environment(\.appTheme) private var theme
    let pc: PCModel
    let workspace: Workspace?
    @Binding var text: String
    let answering: Bool
    var stopping = false
    /// a new chat opens with the keyboard (scenario M03)
    var typesAtOnce = false
    /// what is attached goes with its next question
    var chat: ChatModel?
    let send: () -> Void
    let stop: () -> Void
    /// the chat's: it draws the languages of a dictation with very large text
    @State var dictation = DictationModel()
    @Environment(\.verticalSizeClass) private var height
    @Environment(\.openURL) private var openURL
    @Environment(\.dynamicTypeSize) private var size
    // not private: a private property would make the memberwise initializer private on older compilers
    var scale = BarScale()

    @FocusState private var typing: Bool

    private var empty: Bool { text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if dictation.state == .transcribing {
                HStack(spacing: 8) {
                    ProgressView().controlSize(.small)
                    Text("transcribing").appFont(.footnote).foregroundStyle(Brand.quiet)
                }
                .padding(.leading, 12)
                .accessibilityElement(children: .combine)
            }
            // with very large text its buttons stand in the page, see `cardsInPage`
            if !size.isAccessibilitySize { LanguageOffer(dictation: dictation, pc: pc, text: $text) }
            field
            AINote()
        }
        .alert("permission_title", isPresented: $dictation.denied) {
            Button("open_settings") { if let url = URL(string: UIApplication.openSettingsURLString) { openURL(url) } }
            Button("cancel", role: .cancel) {}
        } message: {
            Text("permission_mic_ios")
        }
    }

    /// The system's field keeps its hint on one line and cuts it ("Fragen S…" with the largest text, the Spanish one on a
    /// small iPhone at the usual size too). So the hint is drawn here: on two lines, smaller if needed, in the height the
    /// field has anyway.
    private var hint: Text { Text(dictation.state == .recording ? "recording" : "message_hint").foregroundStyle(Brand.quiet) }

    private var field: some View {
        HStack(alignment: .bottom, spacing: 2) {
            AttachMenu(pc: pc, workspace: workspace, chat: chat)
            TextField("message_hint", text: $text,
                      prompt: Text(verbatim: ""), axis: .vertical)
                .accessibilityLabel(Text("message_hint"))
                .accessibilityHint(Text("ai_note"))
                .focused($typing)
                .onAppear { if typesAtOnce { typing = true } }
                // an iPhone in landscape has no room for more
                .lineLimit(1...(height == .compact ? 2 : 6))
                // the field keeps the height of the old text size when the size changes while the app is open: a new one is measured afresh (the text stays)
                .id(size)
                .overlay(alignment: .leading) {
                    if text.isEmpty {
                        hint.lineLimit(2).minimumScaleFactor(0.4).allowsHitTesting(false).accessibilityHidden(true)
                    }
                }
                .padding(.vertical, 11)
                // the whole field takes the tap, not only its line of text
                .contentShape(.rect)
                .onTapGesture { typing = true }
            if answering {
                round("stop.fill", label: "stop", action: stop).opacity(stopping ? 0.5 : 1)
            } else if empty {
                HoldToTalk(dictation: dictation, pc: pc) {
                    dictation.release(pc: pc) { text = DictationModel.joined(text, $0) }
                }
            } else {
                round("arrow.up", label: "send", action: sendNow)
            }
        }
        .background(.themeCard, in: .rect(cornerRadius: 22))
    }

    /// the PC learns whether the dictated words were sent; only once the question really went (the field is emptied)
    private func sendNow() {
        let question = text
        send()
        if text != question { dictation.sent(question, pc: pc) }
    }

    private func round(_ image: String, label: LocalizedStringKey, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: image).font(.system(size: 17 * scale.value, weight: .bold)).foregroundStyle(.white)
                .frame(width: 34 * scale.value, height: 34 * scale.value)
                .background { Circle().fill(theme.fill) }
                .frame(width: 44 * scale.value, height: 44 * scale.value)
                .contentShape(.rect)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(Text(label))
        .accessibilityIdentifier(image)
        .accessibilityShowsLargeContentViewer { Image(systemName: image); Text(label) }
    }
}

/// What the next questions search besides the workspace, in sight above the question field
private struct SearchSwitches: View {
    @Bindable var pc: PCModel

    var body: some View {
        // side by side while they fit, else one under the other, each name in full
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 8) { switches }
            VStack(alignment: .leading, spacing: 0) { switches }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    @ViewBuilder private var switches: some View {
        one("use_kb", image: "books.vertical", id: "switch_kb", on: $pc.useKnowledgeBase).accessibilityHint(Text("use_kb_hint"))
        if pc.offersWebSearch { one("web_search", image: "globe", id: "switch_web", on: $pc.useWebSearch) }
    }

    private func one(_ name: LocalizedStringKey, image: String, id: String, on: Binding<Bool>) -> some View {
        Toggle(isOn: on) { Label(name, systemImage: on.wrappedValue ? "checkmark" : image).appFont(.footnote).lineLimit(1) }
            .toggleStyle(.button)
            .buttonBorderShape(.capsule)
            .fixedSize()
            .frame(minHeight: 44)
            .contentShape(.rect)
            .accessibilityLabel(Text(name))
            .accessibilityIdentifier(id)
    }
}

/// The model for the next questions, and the switches where they have no room at the field
struct AskOptions: ToolbarContent {
    @Bindable var pc: PCModel
    var withSwitches = true
    /// in landscape on an iPhone the workspace is chosen here
    var withWorkspace = false

    var body: some ToolbarContent {
        ToolbarItem(placement: .topBarTrailing) {
            Menu {
                if withWorkspace, let workspaces = pc.workspaces, let current = pc.workspace {
                    Picker("workspaces", selection: Binding(get: { current.id }, set: { pc.workspaceID = $0 })) {
                        ForEach(workspaces) { Text(verbatim: L.workspaceName($0.name)).tag($0.id) }
                    }
                }
                Picker("model", selection: $pc.model) {
                    Text("model_default").tag(String?.none)
                    ForEach(pc.models, id: \.self) { Text(verbatim: $0).tag(String?.some($0)) }
                }
                if withSwitches {
                    Toggle(isOn: $pc.useKnowledgeBase) {
                        Text("use_kb")
                        Text("use_kb_hint")
                    }
                    if pc.offersWebSearch { Toggle("web_search", isOn: $pc.useWebSearch) }
                }
            } label: {
                Image(systemName: "slider.horizontal.3").accessibilityLabel(Text("model"))
            }
        }
    }
}

/// What went wrong, with a button to close it
struct NoticeCard: View {
    @Bindable var pc: PCModel
    /// a row of the page, in full height: the page itself scrolls
    var inPage = false
    @Environment(\.verticalSizeClass) private var height

    var body: some View {
        if let notice = pc.notice {
            limited { card(notice, image: "exclamationmark.circle", again: pc.tryAgain) { pc.notice = nil } }
            .background(Color.red.opacity(0.12), in: .rect(cornerRadius: 12))
        }
        if let info = pc.info {
            limited { card(info, image: "clock") { pc.info = nil } }
            .background(.themeCard, in: .rect(cornerRadius: 12))
        }
    }

    @ViewBuilder private func limited(@ViewBuilder _ card: () -> some View) -> some View {
        if inPage { card() } else {
            let card = card()
            AtMostHigh(height: most) { ScrollView { card }.scrollBounceBehavior(.basedOnSize) }
        }
    }

    /// the most a notice takes of the screen; a longer one is scrolled. Two on a low screen share it.
    private var most: CGFloat { height == .compact ? (pc.notice != nil && pc.info != nil ? 70 : 90) : 170 }

    private func card(_ text: String, image: String, again: (@MainActor () async -> Void)? = nil,
                      close: @escaping () -> Void) -> some View {
        HStack(alignment: .top) {
            VStack(alignment: .leading, spacing: 6) {
                Label(text, systemImage: image).appFont(.footnote).fixedSize(horizontal: false, vertical: true)
                if let again {
                    Button { Task { await again() } } label: { Text("try_again").foregroundStyle(Color.primary) }.appFont(.footnote).buttonStyle(.bordered).frame(minHeight: 44)
                }
            }
            Spacer(minLength: 0)
            Button(action: close) { Image(systemName: "xmark").frame(minWidth: 44, minHeight: 44) }
                .accessibilityLabel(Text("close"))
                .tint(Brand.quiet)
                // in a row of a list a plain button would take every tap on the row
                .buttonStyle(.borderless)
        }
        .padding(10)
        // it must not push the screen away, nor its own close button off it
        .textSizeLimit(...(height == .compact ? DynamicTypeSize.accessibility1 : .accessibility3))
    }
}

/// The notice on a page that is a list. Above the bottom edge it covers most of a small screen when the text is very large
/// (a waiting question could not be reached until the notice was closed); there it is the first row instead.
struct NoticeRow: View {
    let pc: PCModel
    var shown = true
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        if shown, size.isAccessibilitySize, pc.notice != nil || pc.info != nil {
            Section { VStack(spacing: 8) { NoticeCard(pc: pc, inPage: true) }.listRowInsets(EdgeInsets()) }.id("notice")
        }
    }
}

/// The other half of `NoticeRow`: above the bottom edge with usual text; with very large text the list goes to the row
struct NoticeAtBottom: ViewModifier {
    let pc: PCModel
    var shown = true
    /// false: the page has its own bar there, with the notice in it
    var atBottom = true
    @Environment(\.dynamicTypeSize) private var size

    func body(content: Content) -> some View {
        ScrollViewReader { scroll in
            content
                .safeAreaInset(edge: .bottom, spacing: atBottom ? nil : 0) {
                    if shown, atBottom, !size.isAccessibilitySize { NoticeCard(pc: pc).padding(.horizontal, 12).padding(.bottom, 8) }
                }
                .onChange(of: [pc.notice, pc.info]) { _, now in
                    guard shown, size.isAccessibilitySize, now.contains(where: { $0 != nil }) else { return }
                    // the row is there only after this change
                    Task { scroll.scrollTo("notice", anchor: .top) }
                }
        }
    }
}

/// As high as its content, at most so high (a scroll view then scrolls)
private struct AtMostHigh: SwiftUI.Layout {
    let height: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let ideal = subviews.first?.sizeThatFits(ProposedViewSize(width: proposal.width, height: nil)) ?? .zero
        return CGSize(width: proposal.width ?? ideal.width, height: min(ideal.height, height))
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        subviews.first?.place(at: bounds.origin, proposal: ProposedViewSize(bounds.size))
    }
}
