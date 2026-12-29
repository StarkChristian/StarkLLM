import Foundation
import Observation
import StarkCore
import StarkLink

/// "Share" from another app: one PDF, photo or document into a workspace of the paired PC, by the app's own upload. A passage
/// of text can go into the question field of the app instead (SharedText). With the
/// app lock on, the person is asked first; until then neither the PC nor its workspaces are shown or asked.
@MainActor @Observable
final class ShareModel {
    enum State: Equatable {
        case starting, locked
        /// no PC is paired, or this file cannot be sent
        case refused(String)
        /// a passage of text: to ask about it, or to send it as a document
        case passage(String)
        case choosing
        case sending(Double)
        case sent(String)
        /// the text waits for the app
        case kept(String)
        case failed(String)
    }

    private(set) var state: State = .starting
    private(set) var workspaces: [Workspace] = []
    private(set) var fileName = ""
    var workspaceID = 0

    let pcName: String
    private let service: ChatService?
    private let lockIsOn: Bool
    private let check: PersonCheck
    private let load: @Sendable () async -> Result<UploadFile, UploadFile.Refused>
    private let text: @Sendable () async -> String?
    private let keep: (String) -> Bool
    private var file: UploadFile?
    private var task: Task<Void, Never>?
    private var asking = false
    private var closed = false

    init(pcName: String, service: ChatService?, lockIsOn: Bool, check: PersonCheck = DeviceOwnerCheck(),
         text: @escaping @Sendable () async -> String? = { nil }, keep: @escaping (String) -> Bool = { SharedText().keep($0) },
         load: @escaping @Sendable () async -> Result<UploadFile, UploadFile.Refused>) {
        self.pcName = pcName
        self.service = service
        self.lockIsOn = lockIsOn
        self.check = check
        self.text = text
        self.keep = keep
        self.load = load
    }

    var workspace: Workspace? { workspaces.first { $0.id == workspaceID } ?? workspaces.first }

    func start() async {
        guard state == .starting || state == .locked, !asking, !closed else { return }
        if lockIsOn {
            asking = true
            defer { asking = false }
            state = .locked
            guard await check.confirm(String(localized: "confirm_action")), !closed else { return }
        }
        state = .starting
        guard let service else {
            state = .refused(String(localized: "share_not_paired_ios"))
            return
        }
        if let passage = await text() {
            if !closed { state = .passage(passage) }
            return
        }
        await prepare(service)
    }

    /// the passage waits for the app: nothing is asked of the PC
    func ask() {
        guard case .passage(let text) = state else { return }
        state = keep(text) ? .kept(String(localized: "share_text_kept_ios")) : .failed(String(localized: "share_text_not_kept_ios"))
    }

    func asDocument() async {
        guard case .passage = state, let service else { return }
        state = .starting
        await prepare(service)
    }

    private func prepare(_ service: ChatService) async {
        switch await load() {
        case .failure(let refused):
            state = .refused(refused.text)
            return
        case .success(let f):
            guard !closed else { return f.delete() }
            file = f
            fileName = f.name
        }
        do {
            let hello = try await service.hello()
            guard hello.signedIn else { return end(.failed(Problem.notSignedIn.text)) }
            guard ["work", "manage"].contains(hello.level) else { return end(.failed(Problem.notAllowed.text)) }
            workspaces = try await service.workspaces()
            guard !closed else { return }
            guard !workspaces.isEmpty else { return end(.failed(String(localized: "no_workspaces"))) }
            state = .choosing
        } catch {
            end(.failed(Self.text(error)))
        }
    }

    func send() {
        guard state == .choosing, let service, let file, let workspace else { return }
        state = .sending(0)
        task = Task {
            do {
                _ = try await service.upload(workspaceID: workspace.id, file: file.url, fileName: file.name, mimeType: file.mimeType) { part in
                    Task { @MainActor [weak self] in self?.progress(part) }
                }
                end(.sent(L.format("uploaded", L.workspaceName(workspace.name))))
            } catch {
                if Task.isCancelled { return end(.failed("")) }
                end(.failed(Self.text(error)))
            }
        }
    }

    /// the sheet closes: nothing more is sent and no copy stays
    func cancel() {
        closed = true
        task?.cancel()
        remove()
    }

    private func progress(_ part: Double) {
        if case .sending(let before) = state, !closed, part > before { state = .sending(part) }
    }

    private func end(_ s: State) {
        state = s
        remove()
    }

    private func remove() {
        file?.delete()
        file = nil
    }

    private static func text(_ error: Error) -> String {
        if case LinkError.fileUnreadable = error { return String(localized: "upload_lost") }
        if let why = UploadReason.text((error as? APIError)?.reason) { return why }
        return ((error as? APIError)?.problem ?? (error is DecodingError ? .server : .unreachable)).text
    }
}
