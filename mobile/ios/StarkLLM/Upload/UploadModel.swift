import Foundation
import Observation
import StarkCore
import StarkLink
import UIKit

/// One document or photo on its way into a workspace: sent in pieces, then the PC reads it
@MainActor @Observable
final class UploadModel {
    enum Phase: Equatable { case sending(Double), reading, ready, failed(String) }

    let name: String
    let workspace: Workspace
    private(set) var phase: Phase = .sending(0)
    private var task: Task<Void, Never>?

    init(name: String, workspace: Workspace) {
        self.name = name
        self.workspace = workspace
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
        case .failed(let why): why
        }
    }

    /// VoiceOver says how it ended, and that it arrived; not every step of the progress
    var announcement: String? { isSending ? nil : text }

    func start(_ file: UploadFile, pc: PCModel, poll: Duration = .seconds(2)) {
        task = Task { await run(file, pc: pc, poll: poll) }
    }

    func cancel() { task?.cancel() }

    private func run(_ file: UploadFile, pc: PCModel, poll: Duration) async {
        let background = UIApplication.shared.beginBackgroundTask(withName: "upload")
        defer { if background != .invalid { UIApplication.shared.endBackgroundTask(background) } }
        let answer: UploadResult
        do {
            defer { file.delete() }
            answer = try await pc.service.upload(workspaceID: workspace.id, file: file.url, fileName: file.name,
                                                 mimeType: file.mimeType) { part in
                Task { @MainActor [weak self] in self?.progress(part) }
            }
        } catch {
            if error is CancellationError || Task.isCancelled { return }
            if case LinkError.fileUnreadable = error {
                phase = .failed(String(localized: "upload_lost"))
                return
            }
            pc.failed(error)
            phase = .failed(pc.notice ?? PairingModel.text(for: .server))
            pc.notice = nil     // the card says it
            return
        }
        phase = .reading
        // the PC reads it (text, OCR, search index): asked every two seconds, for at most ten minutes
        var readable = answer.readable
        var tries = 0
        while readable == nil, tries < 300, !Task.isCancelled {
            try? await Task.sleep(for: poll)
            readable = (try? await pc.service.documentStatus(workspaceID: workspace.id, documentID: answer.id))?.readable
            tries += 1
        }
        guard let readable, !Task.isCancelled else { return }
        phase = readable ? .ready : .failed(String(localized: "upload_unreadable"))
        if readable { await pc.refreshDeadlines() }
    }

    private func progress(_ part: Double) {
        if case .sending(let before) = phase, part > before { phase = .sending(part) }
    }
}
