import Foundation
import NIOCore
import NIOHTTP1
import NIOPosix
import NIOSSL
import StarkCore

/// StarkLLM on the paired PC, through its phone link (`desktop/phonelink.js`). Tries the ways in `routeOrder`: the PC's
/// home addresses (the one that answered last first), the direct way, the relay; always over the pinned TLS.
/// (Android: `StarkApi.kt`. Each request opens its own connection; the PC closes idle ones after 30 s anyway.)
public actor PhoneLink {
    public let addresses: [String]
    public let port: Int
    public let fingerprint: String
    private let token: String?
    /// more headers of every request, asked each time (the user's calendar)
    private let moreHeaders: @Sendable () -> [(String, String)]
    private var relayURL: URL?
    private var relayPlainForTesting = false
    private let group: EventLoopGroup
    private let tls: NIOSSLContext
    private var current: Way?
    private var lastHomeTry = Date.distantPast
    private var direct: DirectTransport?
    /// called when an address of the home network answered: it goes first next time
    private let onAddressWorked: @Sendable (String) -> Void
    /// called when the way to the PC changes (home, direct, relay), for the top bar
    private let onRouteChanged: @Sendable (Route) -> Void

    public init(addresses: [String], port: Int, fingerprint: String, token: String?, relayURL: String? = nil,
                relayID: String? = nil, group: EventLoopGroup = MultiThreadedEventLoopGroup.singleton,
                moreHeaders: @escaping @Sendable () -> [(String, String)] = { [] },
                onAddressWorked: @escaping @Sendable (String) -> Void = { _ in },
                onRouteChanged: @escaping @Sendable (Route) -> Void = { _ in }) throws {
        self.addresses = addresses
        self.port = port
        self.fingerprint = fingerprint
        self.token = token
        self.moreHeaders = moreHeaders
        if let relayURL, let relayID, Relay.isValidURL(relayURL), Relay.isValidID(relayID) {
            self.relayURL = Relay.phoneURL(relayURL: relayURL, id: relayID)
        } else {
            self.relayURL = nil
        }
        self.group = group
        self.tls = try PinnedTLS.context()
        self.onAddressWorked = onAddressWorked
        self.onRouteChanged = onRouteChanged
    }

    /// the longest silence of the PC while it answers a read (ResponseHandler); tests make it short
    var readTimeout: TimeAmount = .seconds(30)

    func setReadTimeout(_ time: TimeAmount) { readTimeout = time }

    /// the way the last answer came
    public var route: Route {
        switch current {
        case .relay: .relay
        case .direct: .direct
        default: .home
        }
    }

    /// The phone's network changed (Wi-Fi <-> mobile data): the direct way is found again, the home addresses come first.
    public func networkChanged() {
        direct = nil
        lastHomeTry = .distantPast
        if current == .direct { current = nil }
    }

    /// A direct way the PC offered and that answered (found by the app through the relay); nil drops it.
    public func useDirect(host: String, port: Int, key: DirectKey?) {
        guard let key, let literal = Direct.literal(host), Direct.isAllowed(literal), (1...65535).contains(port) else {
            direct = nil
            return
        }
        direct = DirectTransport(host: host, port: port, key: key)
    }

    // MARK: requests

    /// Runs the request on the first way that answers with the pinned certificate. Throws `APIError`: `.wrongPC` when
    /// only devices with another certificate answered, else `.unreachable` (`.unreachableAway` when a relay is known).
    public func send(_ request: LinkRequest) async throws -> LinkResponse {
        let away = current == .relay || current == .direct
        // back home: after a minute away from home the home addresses are tried first again
        let homeAgain = away && Date().timeIntervalSince(lastHomeTry) > 60
        if homeAgain || !away { lastHomeTry = Date() }
        let order = routeOrder(home: addresses, direct: direct != nil, relay: relayURL != nil, current: current,
                               homeAgain: homeAgain)
        var last: Error?
        var otherDevice = false
        var silent = false
        for way in order {
            guard let transport = transport(for: way) else { continue }
            let tries = request.method == .GET ? 2 : 1    // a read once more on the same way; never a question
            for _ in 0..<tries {
                let outcome = PinOutcome()
                do {
                    let response = try await exchange(request, transport: transport, way: way, outcome: outcome)
                    if response.status == 403, way == .direct || way == .relay {
                        let body = try await response.collect(limit: 4096)
                        if Problem.refusesWay(status: 403, body: body) {
                            if way == .direct { direct = nil }
                            last = APIError(.awayOff, String(decoding: body.prefix(200), as: UTF8.self))
                            break
                        }
                        arrived(way)
                        return LinkResponse.replay(status: response.status, headers: response.headers, body: body,
                                                   channel: response.channel)
                    }
                    arrived(way)
                    return response
                } catch {
                    if Task.isCancelled { throw CancellationError() }
                    if outcome.wasMismatch {
                        // another device has this address now: nothing was sent to it; the PC may be at another one
                        otherDevice = true
                        break
                    }
                    if case LinkError.fileUnreadable = error { throw error }
                    // the PC is there and took the request: another way would meet the same PC. A read is asked once more.
                    if outcome.wasSilent {
                        if request.method != .GET || silent { throw APIError(.noAnswer, sent: request.method != .GET) }
                        silent = true
                        last = error
                        continue
                    }
                    last = error
                    if way == .direct { direct = nil }
                    // the request went out, then the connection broke: the PC may be working on it already. Only a
                    // read is asked again; a question is never sent twice (plan, section 2.4)
                    if outcome.wasSent, request.method != .GET { throw unreachable(error, sent: true) }
                    if way == .direct { break }
                }
            }
        }
        if otherDevice { throw APIError(.wrongPC) }
        throw unreachable(last)
    }

    private func unreachable(_ error: Error?, sent: Bool = false) -> APIError {
        APIError(relayURL != nil ? .unreachableAway : .unreachable, error.map { "\($0)" } ?? "", sent: sent)
    }

    private func transport(for way: Way) -> Transport? {
        switch way {
        case .home(let address): HomeTransport(host: address, port: port)
        case .direct: direct
        case .relay: relayURL.map { RelayTransport(url: $0, plainForTesting: relayPlainForTesting) }
        }
    }

    private func arrived(_ way: Way) {
        if current == way { return }
        let before = route
        current = way
        if case .home(let address) = way { onAddressWorked(address) }
        if route != before { onRouteChanged(route) }
    }

    private func exchange(_ request: LinkRequest, transport: Transport, way: Way, outcome: PinOutcome) async throws -> LinkResponse {
        let timeout: TimeAmount = switch way {
        case .home: .seconds(4)
        case .direct: .seconds(9)
        case .relay: .seconds(20)
        }
        let channel = try await transport.connect(group: group, timeout: timeout)
        let headPromise = channel.eventLoop.makePromise(of: HTTPResponseHead.self)
        let (body, continuation) = AsyncThrowingStream<Data, Error>.makeStream()
        let pin = fingerprint
        let tls = self.tls
        let handler = ResponseHandler(head: headPromise, continuation: continuation, reads: request.method == .GET,
                                      readTimeout: readTimeout, outcome: outcome)
        do {
            try await channel.eventLoop.submit {
                let sync = channel.pipeline.syncOperations
                try sync.addHandler(PinnedTLS.handler(context: tls, pin: pin, outcome: outcome))
                try sync.addHTTPClientHandlers()
                try sync.addHandler(handler)
            }.get()
            var head = HTTPRequestHead(version: .http1_1, method: request.method, uri: request.path)
            head.headers.add(name: "Host", value: hostHeader(way))
            head.headers.add(name: "Accept", value: "application/json")
            if let token { head.headers.add(name: deviceHeader, value: token) }
            for (name, value) in moreHeaders() { head.headers.add(name: name, value: value) }
            for (name, value) in request.headers { head.headers.add(name: name, value: value) }
            head.headers.add(name: "Content-Length", value: String(try request.contentLength()))
            let requestHead = head
            try await withTaskCancellationHandler {
                try await write(request, head: requestHead, to: channel, answered: headPromise.futureResult) {
                    channel.eventLoop.execute { handler.touch() }
                }
            } onCancel: {
                channel.close(promise: nil)
            }
            outcome.sent()
            channel.eventLoop.execute { handler.touch() }
            let responseHead = try await withTaskCancellationHandler {
                try await headPromise.futureResult.get()
            } onCancel: {
                channel.close(promise: nil)
            }
            return LinkResponse(status: Int(responseHead.status.code), headers: responseHead.headers, body: body, channel: channel)
        } catch {
            channel.close(promise: nil)
            throw error
        }
    }

    /// Writes the request; a file goes piece by piece, each when the connection took the one before (so the relay's
    /// limit on waiting bytes is kept and the progress is real).
    private func write(_ request: LinkRequest, head: HTTPRequestHead, to channel: Channel,
                       answered: EventLoopFuture<HTTPResponseHead>, went: () -> Void) async throws {
        func part(_ data: Data) -> HTTPClientRequestPart { .body(.byteBuffer(channel.allocator.buffer(bytes: data))) }
        channel.write(HTTPClientRequestPart.head(head), promise: nil)
        if let data = request.body, !data.isEmpty { channel.write(part(data), promise: nil) }
        guard let file = request.file else {
            try await channel.writeAndFlush(HTTPClientRequestPart.end(nil)).get()
            return
        }
        guard let handle = try? FileHandle(forReadingFrom: file) else { throw LinkError.fileUnreadable }
        defer { try? handle.close() }
        let total = max(1, try request.contentLength() - (request.body?.count ?? 0) - (request.tail?.count ?? 0))
        var sent = 0
        do {
            while true {
                let next: Data?
                do { next = try handle.read(upToCount: LinkRequest.piece) } catch { throw LinkError.fileUnreadable }
                guard let data = next, !data.isEmpty else { break }
                try Task.checkCancellation()
                try await channel.writeAndFlush(part(data)).get()
                went()
                sent += data.count
                request.onProgress?(min(1, Double(sent) / Double(total)))
            }
            if let tail = request.tail { channel.write(part(tail), promise: nil) }
            try await channel.writeAndFlush(HTTPClientRequestPart.end(nil)).get()
        } catch {
            if Task.isCancelled { throw CancellationError() }
            if case LinkError.fileUnreadable = error { throw error }
            // the PC may refuse before it read everything (too large, not allowed): its answer says why
            channel.eventLoop.scheduleTask(in: .seconds(2)) { channel.close(promise: nil) }
            guard (try? await answered.get()) != nil else { throw error }
        }
    }

    private func hostHeader(_ way: Way) -> String {
        switch way {
        case .home(let address): "\(address):\(port)"
        case .direct: "starkllm-direct.invalid:\(port)"
        case .relay: "starkllm-relay.invalid:\(port)"
        }
    }

    // MARK: the calls of the app

    /// the body of a success, else the problem the PC named
    public func checked(_ request: LinkRequest) async throws -> Data {
        var (response, body) = (try await send(request), Data())
        do {
            body = try await response.collect()
        } catch LinkError.noAnswer {
            // silent in the middle of the answer; a read is asked once more
            guard request.method == .GET else { throw APIError(.noAnswer, sent: true) }
            response = try await send(request)
            do { body = try await response.collect() } catch LinkError.noAnswer { throw APIError(.noAnswer) }
        }
        guard response.isSuccess else {
            throw APIError(Problem.of(status: response.status, body: body),
                           "\(response.status) \(String(decoding: body.prefix(200), as: UTF8.self))")
        }
        return body
    }

    public func get<T: Decodable>(_ path: String, as type: T.Type = T.self) async throws -> T {
        try JSONDecoder().decode(T.self, from: try await checked(LinkRequest(.GET, path)))
    }

    public func post<T: Decodable>(_ path: String, _ value: some Encodable, as type: T.Type = T.self) async throws -> T {
        try JSONDecoder().decode(T.self, from: try await checked(.json(.POST, path, value)))
    }

    public func pair(code: String, deviceName: String, replaces: String? = nil, replacesToken: String? = nil) async throws -> PairResponse {
        try await post("/phone/v1/pair", PairRequest(code: code, name: deviceName, replaces: replaces, replacesToken: replacesToken))
    }

    public func hello() async throws -> Hello { try await get("/phone/v1/hello") }

    public func workspaces() async throws -> [Workspace] { try await get("/api/v1/workspaces/") }

    public func chats(workspaceID: Int) async throws -> [ChatSummary] { try await get("/api/v1/chat/sessions/\(workspaceID)") }

    public func session(chatID: Int) async throws -> ChatSession { try await get("/api/v1/chat/session/\(chatID)") }

    /// Stops the answer that is being written in a chat; the PC saves what there is (closing the connection does not
    /// stop it: docs/phone-answer-api.md). Safe to repeat.
    public func stopAnswer(chatID: Int) async throws {
        _ = try await checked(LinkRequest(.POST, "/api/v1/chat/session/\(chatID)/stop"))
    }

    public func deleteChat(chatID: Int) async throws {
        _ = try await checked(LinkRequest(.DELETE, "/api/v1/chat/session/\(chatID)"))
    }

    /// a document or photo into a workspace; the PC reads it like any other upload
    public func upload(workspaceID: Int, file: URL, fileName: String, mimeType: String,
                       onProgress: @escaping @Sendable (Double) -> Void) async throws -> UploadResult {
        let data = try await checked(.upload("/api/v1/documents/\(workspaceID)/upload", file: file, fileName: fileName,
                                             mimeType: mimeType, onProgress: onProgress))
        return try JSONDecoder().decode(UploadResult.self, from: data)
    }

    /// how far the PC is with reading a document
    public func documentStatus(workspaceID: Int, documentID: Int) async throws -> UploadResult {
        try await get("/api/v1/documents/\(workspaceID)/documents/\(documentID)/status")
    }

    /// Dictation: the recording is turned into text by the speech model on the PC, not by an online service
    /// The PC chooses among the user's languages (`languages=auto`); `uiLanguage` is the app's language, for a user
    /// who named none (docs/dictation-languages.md).
    public func transcribe(audio: Data, fileName: String, mimeType: String, uiLanguage: String?) async throws -> Transcription {
        let data = try await checked(.multipart("/api/v1/voice/transcribe", file: audio, fileName: fileName, mimeType: mimeType,
                                                fields: [("languages", "auto")] + (uiLanguage.map { [("ui_language", $0)] } ?? [])))
        return Self.trimmed(try JSONDecoder().decode(Transcription.self, from: data))
    }

    /// the same recording written down in another of the user's languages; 410 when the PC no longer has it
    public func transcribeAgain(id: String, language: String) async throws -> Transcription {
        Self.trimmed(try await post("/api/v1/voice/again", Again(id: id, language: language)))
    }

    /// the dictated text was sent (or thrown away): the PC forgets the recording; a kept text counts for the languages
    public func dictationDone(id: String, kept: Bool) async throws {
        _ = try await checked(.json(.POST, "/api/v1/voice/done", Done(id: id, kept: kept)))
    }

    private struct Again: Encodable { let id: String, language: String }
    private struct Done: Encodable { let id: String, kept: Bool }

    private static func trimmed(_ t: Transcription) -> Transcription {
        var t = t
        t.text = t.text.trimmingCharacters(in: .whitespacesAndNewlines)
        return t
    }

    public func pcStatus() async throws -> PCStatus { try await get("/phone/v1/status") }

    public func engineStatus() async throws -> EngineStatus { try await get("/api/v1/dashboard/system-status") }

    /// an action on the PC itself ("backup-now", "go-offline"): level "manage"
    public func action(_ name: String) async throws -> Bool {
        let data = try await checked(LinkRequest(.POST, "/phone/v1/actions/\(name)", headers: [("Content-Type", "application/json")],
                                                 body: Data("{}".utf8)))
        return try JSONDecoder().decode(ActionResult.self, from: data).ok
    }

    public func models() async throws -> [String] {
        try await get("/api/v1/chat/models", as: ModelList.self).models.filter(isChatModel)
    }

    public func deadlines() async throws -> Deadlines { try await get("/api/v1/dashboard/deadlines") }

    public func home() async throws -> Home { try await get("/api/v1/dashboard/home") }

    public func inboxCount() async throws -> Int { try await get("/api/v1/dashboard/inbox/count", as: InboxCount.self).newCount }

    public func setDeadlineDone(key: String, done: Bool) async throws {
        _ = try await checked(.json(.PUT, "/api/v1/dashboard/deadlines/done", DoneRequest(key: key, done: done)))
    }

    /// Sends a question and streams the answer: `onText` gets the whole answer so far after every piece. Returns the
    /// chat's id (new chats get one from the PC). Cancelling the task stops the answer (the connection is closed).
    public func ask(_ request: ChatRequest, onChat: @Sendable (Int) -> Void = { _ in },
                    onText: @Sendable (String) -> Void) async throws -> Int {
        let response = try await send(.json(.POST, "/api/v1/chat/", request))
        guard response.isSuccess else {
            let body = try await response.collect(limit: 4096)
            throw APIError(Problem.of(status: response.status, body: body), "\(response.status)")
        }
        let chatID = response.headers.first(name: "X-Chat-ID").flatMap(Int.init) ?? request.chatID ?? 0
        onChat(chatID)
        var text = UTF8Stream()
        try await withTaskCancellationHandler {
            for try await piece in response.body {
                text.append(piece)
                onText(text.text)
            }
        } onCancel: {
            response.cancel()
        }
        // a cancelled stream just ends: "Stop" is not a complete answer
        try Task.checkCancellation()
        text.finish()
        onText(text.text)
        return chatID
    }
}

extension LinkResponse {
    /// a response whose body was read already (to look at a 403), handed on as it was
    static func replay(status: Int, headers: HTTPHeaders, body: Data, channel: Channel) -> LinkResponse {
        let (stream, continuation) = AsyncThrowingStream<Data, Error>.makeStream()
        continuation.yield(body)
        continuation.finish()
        return LinkResponse(status: status, headers: headers, body: stream, channel: channel)
    }
}

extension PhoneLink {
    /// whether a direct way is in use (tests, and the app's "Connected · away · direct")
    public var hasDirect: Bool { direct != nil }

    /// tests only: a direct way to this machine, which `useDirect` refuses (only public addresses)
    func setDirectForTesting(_ transport: DirectTransport) { direct = transport }

    /// tests only: the relay of relay/server.js on this machine (ws://, no TLS to the relay; the pinned TLS inside is
    /// the same), which the pairing code's checks refuse
    func setRelayForTesting(url: String, id: String) {
        relayURL = Relay.phoneURL(relayURL: url, id: id)
        relayPlainForTesting = true
    }
}
