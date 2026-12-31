import Foundation
import Observation
import StarkCore
import StarkLink
import UIKit

/// One document or photo on its way into a workspace: sent in pieces, then the PC reads it
@MainActor @Observable
final class UploadModel {
    enum Phase: Equatable {
        case sending(Double), reading, ready, failed(String)
        /// the connection broke while it was sent, with what the card says: the same file can be sent again
        case cut(String)
    }

    let name: String
    let workspace: Workspace
    private(set) var phase: Phase = .sending(0)
    private var task: Task<Void, Never>?
    /// the copy of a cut upload, for "Send again"; deleted when the card is closed or replaced
    private var kept: UploadFile?

    /// the chat it was attached in, if any
    private weak var chat: ChatModel?

    init(name: String, workspace: Workspace, chat: ChatModel? = nil) {
        self.name = name
        self.workspace = workspace
        self.chat = chat
    }

    /// a file that cannot be sent at all
    init(refused: UploadFile.Refused, workspace: Workspace) {
        name = ""
        self.workspace = workspace
        phase = .failed(refused.text)
    }

    var isSending: Bool { if case .sending = phase { true } else { false } }

    /// what the card says
    var text: String {
        switch phase {
        case .sending: String(localized: "uploading")
        case .reading: L.format("uploaded", L.workspaceName(workspace.name))
        case .ready: String(localized: "upload_ready")
        case .failed(let why), .cut(let why): why
        }
    }

    /// VoiceOver says how it ended, and that it arrived; not every step of the progress
    var announcement: String? { isSending ? nil : text }

    func start(_ file: UploadFile, pc: PCModel, poll: Duration = .seconds(2)) {
        task = Task { await run(file, pc: pc, poll: poll) }
    }

    /// the same file once more; a PC that has it already takes it as the same document
    func sendAgain(pc: PCModel, poll: Duration = .seconds(2)) {
        guard case .cut = phase, let file = kept else { return }
        kept = nil
        phase = .sending(0)
        start(file, pc: pc, poll: poll)
    }

    func cancel() {
        task?.cancel()
        kept?.delete()
        kept = nil
    }

    private func run(_ file: UploadFile, pc: PCModel, poll: Duration) async {
        let background = BackgroundTime("upload")
        defer { background.end() }
        let answer: UploadResult
        do {
            answer = try await pc.service.upload(workspaceID: workspace.id, file: file.url, fileName: file.name,
                                                 mimeType: file.mimeType) { part in
                Task { @MainActor [weak self] in self?.progress(part) }
            }
        } catch {
            if await wasCut(by: error, pc: pc), !Task.isCancelled {
                kept = file
                return
            }
            file.delete()
            if error is CancellationError || Task.isCancelled { return }
            if case LinkError.fileUnreadable = error {
                phase = .failed(String(localized: "upload_lost"))
                return
            }
            pc.failed(error)
            phase = .failed(UploadReason.text((error as? APIError)?.reason) ?? pc.notice ?? PairingModel.text(for: .server))
            pc.notice = nil     // the card says it
            return
        }
        file.delete()
        chat?.attached(answer.id, name: file.name)
        phase = .reading
        // the PC reads it (text, OCR, search index): asked every two seconds, for at most ten minutes
        var last = answer
        var tries = 0
        while last.readable == nil, tries < 300, !Task.isCancelled {
            try? await Task.sleep(for: poll)
            last = (try? await pc.service.documentStatus(workspaceID: workspace.id, documentID: answer.id)) ?? last
            tries += 1
        }
        guard let readable = last.readable, !Task.isCancelled else { return }
        phase = readable ? .ready : .failed(UploadReason.text(last.reason, reindexHelps: last.reindexHelps)
                                                  ?? String(localized: "upload_unreadable"))
        if readable { await pc.refreshDeadlines() }
    }

    /// The connection broke: the PC is asked once more before the card says that it cannot be reached.
    private func wasCut(by error: Error, pc: PCModel) async -> Bool {
        if error is CancellationError || error is DecodingError || Task.isCancelled { return false }
        if case LinkError.fileUnreadable = error { return false }
        if let problem = (error as? APIError)?.problem,
           ![.unreachable, .unreachableAway, .pcOffline, .noAnswer, .notReady, .tooManyTries].contains(problem) { return false }
        let still = await pc.stillAway()
        guard !Task.isCancelled else { return false }
        if let still {
            pc.failed(still)
            phase = .cut(pc.notice ?? PairingModel.text(for: .unreachable))
            pc.notice = nil     // the card says it
        } else {
            phase = .cut(String(localized: "upload_cut"))
        }
        return true
    }

    private func progress(_ part: Double) {
        if case .sending(let before) = phase, part > before { phase = .sending(part) }
    }
}
