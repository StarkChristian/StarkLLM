import Foundation
import NIOCore
import NIOHTTP1
import NIOPosix
import NIOSSL
import StarkCore

/// StarkLLM on the paired PC, through its phone link (`desktop/phonelink.js`). Tries the ways in `routeOrder`: the PC's
/// home addresses (the one that answered last first), the direct way, the relay; always over the pinned TLS.
/// (Android: `StarkApi.kt`. Each request opens its own connection; the PC closes idle ones after 30 s anyway. The one
/// exception is the direct UDP way, whose connection costs a round trip through the relay and a few probes: it is kept
/// for the next request while it is idle, as Android's connection pool does.)
public actor PhoneLink {
    public let addresses: [String]
    public let port: Int
    /// the certificates that are accepted: the current one and, while the PC has announced one, the next
    public private(set) var pins: LinkPins
    /// Keeps what a hello changes about the certificates: the fingerprint it came over and the next one it announced.
    /// Returns what is stored now, nil when it could not be stored: then nothing changes here either, so the PC never
    /// hears of a next certificate that a restart of the app would forget. No `keepPins`: they never change.
    private let keepPins: (@Sendable (_ over: String, _ next: String?) -> LinkPins?)?
    private let token: String?
    /// more headers of every request, asked each time (the user's calendar)
    private let moreHeaders: @Sendable () -> [(String, String)]
    private var relay: RelayRoute?
    private let group: EventLoopGroup
    private let tls: NIOSSLContext
    private var current: Way?
    /// the last way that worked was away from home (the direct way or the relay); the app keeps it between starts.
    /// Then a home address gets one try of 1.5 s instead of two of 4 s.
    private var lastAway: Bool
    private var lastHomeTry = Date.distantPast
    private var direct: (any Transport)?
    /// look for a direct way after answers through the relay (the app: yes; tests choose)
    private let tryDirect: Bool
    private var udpConfig: UDPConfig = .internet
    private var directBusy = false
    private var directTriedAt = Date.distantPast
    /// idle connections of the direct UDP way
    private let kept = KeptConnections()
    /// connections the direct UDP way opened (tests: one is used again)
    private(set) var udpConnects = 0
    static let directRetry: TimeInterval = 120
    /// called when an address of the home network answered: it goes first next time
    private let onAddressWorked: @Sendable (String) -> Void
    /// stores the PC's ids at the relay when they change, with the relay's address when a pairing without a relay takes
    /// one (nil: the address stays); false: they could not be stored, and nothing changes here either
    private let keepRelayIDs: @Sendable (RelayIDs, String?) -> Bool
    /// tests only: what stands for a home address
    private var homeForTesting: (@Sendable (String) -> any Transport)?
    /// called when the way to the PC changes (home, direct, relay), for the top bar
    private let onRouteChanged: @Sendable (Route) -> Void

    public init(addresses: [String], port: Int, fingerprint: String, nextPin: String? = nil, token: String?, relayURL: String? = nil,
                relayID: String? = nil, earlierRelayID: String? = nil, group: EventLoopGroup = MultiThreadedEventLoopGroup.singleton,
                moreHeaders: @escaping @Sendable () -> [(String, String)] = { [] },
                onAddressWorked: @escaping @Sendable (String) -> Void = { _ in },
                keepPins: (@Sendable (_ over: String, _ next: String?) -> LinkPins?)? = nil,
                keepRelayIDs: @escaping @Sendable (RelayIDs, String?) -> Bool = { _, _ in true },
                onRouteChanged: @escaping @Sendable (Route) -> Void = { _ in }, tryDirect: Bool = false,
                startAway: Bool = false) throws {
        self.lastAway = startAway
        self.addresses = addresses
        self.port = port
        self.pins = LinkPins(pin: fingerprint, nextPin: nextPin)
        self.keepPins = keepPins
        self.token = token
        self.moreHeaders = moreHeaders
        if let relayURL, Relay.isValidURL(relayURL), let ids = RelayIDs(current: relayID, earlier: earlierRelayID) {
            self.relay = RelayRoute(base: relayURL, ids: ids)
        }
        self.group = group
        self.tls = try PinnedTLS.context()
        self.onAddressWorked = onAddressWorked
        self.keepRelayIDs = keepRelayIDs
        self.onRouteChanged = onRouteChanged
        self.tryDirect = tryDirect
    }

    /// the longest silence of the PC while it answers a read (ResponseHandler); tests make it short
    var readTimeout: TimeAmount = .seconds(30)

    func setReadTimeout(_ time: TimeAmount) { readTimeout = time }

    /// the longest silence of the PC in the middle of an answer of the model (ResponseHandler); tests make it short
    var answerTimeout: TimeAmount = .minutes(7)

    func setAnswerTimeout(_ time: TimeAmount) { answerTimeout = time }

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
        dropDirect()
        directTriedAt = .distantPast
        lastHomeTry = .distantPast
    }

    /// The app is on the screen again: the direct way is found again (the routers may have forgotten its path). The home
    /// addresses are not put first: away from home they would only time out; after a minute they are tried again anyway.
    public func cameBack() {
        dropDirect()
        directTriedAt = .distantPast
    }

    /// The app left the screen: iOS suspends it soon and the routers forget the UDP path, so the direct way is dropped
    /// now; it is found again after the next answer through the relay.
    public func leftForeground() {
        dropDirect()
    }

    private func dropDirect() {
        direct = nil
        if current == .direct { current = nil }
        kept.setOpen(false)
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
        let order = routeOrder(home: addresses, direct: direct != nil, relay: relay != nil, current: current,
                               homeAgain: homeAgain)
        var last: Error?
        var otherDevice = false
        var silent = false
        for way in order {
            guard let transport = transport(for: way) else { continue }
            // a read once more on the same way; never a question. Away last time: a home address gets one short try
            let tries = request.method == .GET && !(way.isHome && lastAway) ? 2 : 1
            for _ in 0..<tries {
                let outcome = PinOutcome()
                do {
                    let response = try await exchange(request, transport: transport, way: way, outcome: outcome)
                    if response.status == 403, way == .direct || way == .relay {
                        let body = try await response.collect(limit: 4096)
                        if Problem.refusesWay(status: 403, body: body) {
                            relayMove(transport, tookThisDevice: false, body: body)
                            if way == .direct { dropDirect() }
                            last = APIError(.awayOff, String(decoding: body.prefix(200), as: UTF8.self))
                            break
                        }
                        arrived(way)
                        return LinkResponse.replay(status: response.status, headers: response.headers, body: body,
                                                   channel: response.channel, fingerprint: response.fingerprint)
                    }
                    arrived(way)
                    if response.status == 200 { relayMove(transport, tookThisDevice: true) }
                    if way == .relay { maybeGoDirect() }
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
                    if way == .direct { dropDirect() }
                    // the PC has more addresses: the next one, or the relay, is worth more than this one again
                    if way.isHome, addresses.count > 1, !outcome.wasVerified { break }
                    // the relay knows no PC with these ids: asked again at once it says the same
                    if case LinkError.relayUnknownPC = error { break }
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

    // MARK: the direct way

    // after an answer through the relay: ask the PC for a direct way, in the background (the answer is not delayed);
    // again after two minutes or a network change
    private func maybeGoDirect() {
        guard tryDirect, relay != nil, direct == nil, !directBusy,
              Date().timeIntervalSince(directTriedAt) > Self.directRetry else { return }
        directBusy = true
        directTriedAt = Date()
        Task { await goDirect() }
    }

    /// Asks the PC (through the relay) for its direct ways and tries them: the router port, then UDP through NAT. The
    /// first whose hello says "direct" is used from now on. A PC that says `direct-off` (the relay's switch, or the
    /// user's) offers none, and the relay stays the way.
    func goDirect() async {
        defer { directBusy = false }
        guard let offer = await relayOffer(),
              let id = Base64URL.decode(offer.keyID), let secret = Base64URL.decode(offer.key) else { return }
        let key = DirectKey(id: Array(id), secret: Array(secret),
                            expiresAt: Date().addingTimeInterval(TimeInterval(max(offer.expiresIn - 60, 0))))
        var ways: [any Transport] = []
        if let m = offer.mapped, Direct.isAllowed(Direct.literal(m.host)), (1...65535).contains(m.port) {
            ways.append(DirectTransport(host: m.host, port: m.port, key: key))
        }
        if offer.udp {
            // the hello's connection is kept for the requests after it
            kept.setOpen(true)
            let config = udpConfig
            ways.append(UDPTransport(key: key, config: config) { [weak self] session, keyID, mine in
                guard let self else { throw LinkError.closed }
                return try await self.udpSignal(session: session, keyID: keyID, mine: mine)
            })
        }
        for way in ways {
            guard direct == nil else { return }
            do {
                let response = try await exchange(helloRequest, transport: way, way: .direct,
                                                  outcome: PinOutcome())
                let body = try await response.collect(limit: 64 << 10)
                guard response.isSuccess, let hello = try? JSONDecoder().decode(Hello.self, from: body), hello.route == .direct else { continue }
                learn(hello, from: response)
                direct = way
                arrived(.direct)
                if !(way is UDPTransport) { kept.setOpen(false) }
                return
            } catch {
                continue
            }
        }
        if direct == nil { kept.setOpen(false) }
    }

    private func relayOffer() async -> DirectOffer? {
        guard let relay = transport(for: .relay),
              let request = try? LinkRequest.json(.POST, "/phone/v1/direct/offer", [String: String]()),
              let response = try? await exchange(request, transport: relay, way: .relay, outcome: PinOutcome()),
              let body = try? await response.collect(limit: 64 << 10), response.isSuccess else { return nil }
        return try? JSONDecoder().decode(DirectOffer.self, from: body)
    }

    // the UDP way: tells the PC (through the relay) a session, the key id and this phone's public address and port; the
    // PC answers its own and starts probing
    private func udpSignal(session: [UInt8], keyID: [UInt8], mine: [DirectAddress]) async throws -> [DirectAddress] {
        guard let relay = transport(for: .relay) else { throw LinkError.directRefused("no relay") }
        let body = UdpRequest(keyID: Base64URL.encode(Data(keyID)), session: session.map { String(format: "%02x", $0) }.joined(),
                              candidates: mine)
        let response = try await exchange(try LinkRequest.json(.POST, "/phone/v1/direct/udp", body), transport: relay,
                                          way: .relay, outcome: PinOutcome())
        let data = try await response.collect(limit: 64 << 10)
        guard response.isSuccess else { throw LinkError.directRefused("udp \(response.status)") }
        return try JSONDecoder().decode(UdpAnswer.self, from: data).candidates
    }

    private func unreachable(_ error: Error?, sent: Bool = false) -> APIError {
        APIError(relay != nil ? .unreachableAway : .unreachable, error.map { "\($0)" } ?? "", sent: sent)
    }

    private func transport(for way: Way) -> Transport? {
        switch way {
        case .home(let address): homeForTesting?(address) ?? HomeTransport(host: address, port: port)
        case .direct: direct
        case .relay: relay.map(RelayTry.init)
        }
    }

    /// The move to the PC's new id at the relay is over once the PC answered there, or once it says on the earlier id that
    /// this device has its own ("wrong-device").
    private func relayMove(_ transport: Transport, tookThisDevice: Bool, body: Data = Data()) {
        guard let ids = relay?.ids, let earlier = ids.earlier, let used = (transport as? RelayTry)?.used else { return }
        let over = tookThisDevice ? used == ids.current
            : used == earlier && String(decoding: body, as: UTF8.self).contains("wrong-device")
        if over, keepRelayIDs(ids.moved, nil) { relay?.ids = ids.moved }
    }

    private func arrived(_ way: Way) {
        if case .home = way { lastAway = false } else { lastAway = true }
        if current == way { return }
        let before = route
        current = way
        if case .home(let address) = way { onAddressWorked(address) }
        if route != before { onRouteChanged(route) }
    }

    /// How long one home address may take to connect. At home the PC answers within a few ms; elsewhere, or behind a
    /// firewall that drops the connection silently, the address only times out. Away last time: with 4 s twice the app
    /// waited 8 s at every start. Several addresses: 10 s for all of them together, because the app gives up its hello
    /// after 20 s (PCModel) and the relay, which comes after them, must still get its turn.
    static func homeTimeout(addresses: Int, lastAway: Bool) -> TimeAmount {
        let most: Int64 = lastAway ? 1500 : addresses > 1 ? 2500 : 4000
        return .milliseconds(min(most, 10_000 / Int64(max(addresses, 1))))
    }

    private func exchange(_ request: LinkRequest, transport: Transport, way: Way, outcome: PinOutcome) async throws -> LinkResponse {
        let timeout: TimeAmount = switch way {
        case .home: Self.homeTimeout(addresses: addresses.count, lastAway: lastAway)
        case .direct: .seconds(9)
        case .relay: .seconds(20)
        }
        let keeps = transport is UDPTransport
        var reused = keeps ? kept.take() : nil
        // opened with a certificate that is not accepted any more
        if let old = reused, !pins.accepts(old.fingerprint) {
            old.channel.close(promise: nil)
            reused = nil
        }
        let isNew = reused == nil
        if keeps && isNew { udpConnects += 1 }
        let channel: Channel
        if let reused {
            channel = reused.channel
        } else {
            channel = try await transport.connect(group: group, timeout: timeout)
        }
        // a kept connection showed the pinned certificate when it was opened
        if let reused { outcome.verified(reused.fingerprint) }
        let headPromise = channel.eventLoop.makePromise(of: HTTPResponseHead.self)
        let (body, continuation) = AsyncThrowingStream<Data, Error>.makeStream()
        let pins = pins
        let tls = self.tls
        var onIdle: (@Sendable (Channel) -> Void)?
        if keeps {
            let kept = kept
            onIdle = { channel in kept.put(channel, fingerprint: outcome.fingerprint ?? "") }
        }
        let handler = ResponseHandler(head: headPromise, continuation: continuation, reads: request.method == .GET,
                                      readTimeout: readTimeout, answerTimeout: answerTimeout, outcome: outcome, onIdle: onIdle)
        do {
            try await channel.eventLoop.submit {
                let sync = channel.pipeline.syncOperations
                if isNew {
                    try sync.addHandler(PinnedTLS.handler(context: tls, pins: pins, outcome: outcome))
                    try sync.addHTTPClientHandlers()
                }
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
            return LinkResponse(status: Int(responseHead.status.code), headers: responseHead.headers, body: body,
                                channel: channel, fingerprint: outcome.fingerprint)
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
    public func checked(_ request: LinkRequest) async throws -> Data { try await answer(request).body }

    private func answer(_ request: LinkRequest) async throws -> (response: LinkResponse, body: Data) {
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
                           "\(response.status) \(String(decoding: body.prefix(200), as: UTF8.self))", reason: Problem.reason(in: body))
        }
        return (response, body)
    }

    public func get<T: Decodable>(_ path: String, as type: T.Type = T.self) async throws -> T {
        try JSONDecoder().decode(T.self, from: try await checked(LinkRequest(.GET, path)))
    }

    public func post<T: Decodable>(_ path: String, _ value: some Encodable, as type: T.Type = T.self) async throws -> T {
        try JSONDecoder().decode(T.self, from: try await checked(.json(.POST, path, value)))
    }

    /// Waits until the person at the PC allows this device (up to two minutes); cancelled meanwhile, the PC stores nothing.
    public func pair(code: String, deviceName: String, replaces: String? = nil, replacesToken: String? = nil,
                     nonce: String? = nil) async throws -> PairResponse {
        try await post("/phone/v1/pair", PairRequest(code: code, name: deviceName, replaces: replaces,
                                                     replacesToken: replacesToken, nonce: nonce))
    }

    /// The PC says hello; from 2.10 with its id at the relay, which is stored and then used (it came over the pinned TLS,
    /// so from the PC itself), and with its next certificate (`LinkPins`). A pairing without a relay takes the relay's
    /// address too, only together with such an id; one that has a relay keeps its address whatever the hello says
    /// (relay-id-move.json).
    public func hello() async throws -> Hello {
        let (response, body) = try await answer(helloRequest)
        let hello = try JSONDecoder().decode(Hello.self, from: body)
        learn(hello, from: response)
        if let route = relay {
            if let ids = route.ids.learning(hello.relayID), keepRelayIDs(ids, nil) { relay?.ids = ids }
        } else if let url = hello.relayURL, let ids = RelayIDs(current: hello.relayID), keepRelayIDs(ids, url) {
            relay = RelayRoute(base: url, ids: ids)
        }
        return hello
    }

    /// while a next certificate is stored here, the PC hears it: it may change to it once every phone is ready
    private var helloRequest: LinkRequest {
        LinkRequest(.GET, "/phone/v1/hello", headers: pins.nextPin.map { [(nextPinHeader, $0)] } ?? [])
    }

    /// what the PC's hello says about its certificates (`LinkPins`); it counts only as an answer to this phone's token
    private func learn(_ hello: Hello, from response: LinkResponse) {
        guard let keepPins, token != nil, response.status == 200, let over = response.fingerprint,
              pins.after(helloOver: over, announcing: hello.nextPin) != pins,
              let stored = keepPins(over, hello.nextPin) else { return }
        pins = stored
    }

    public func workspaces() async throws -> [Workspace] { try await get("/api/v1/workspaces/") }

    public func chats(workspaceID: Int) async throws -> [ChatSummary] { try await get("/api/v1/chat/sessions/\(workspaceID)") }

    public func session(chatID: Int) async throws -> ChatSession { try await get("/api/v1/chat/session/\(chatID)") }

    /// Stops the answer that is being written in a chat; the PC saves what there is (closing the connection does not
    /// stop it: docs/phone-answer-api.md). Safe to repeat.
    public func stopAnswer(requestID: String) async throws {
        _ = try await checked(.json(.POST, "/api/v1/chat/stop", StopRequest(requestID: requestID)))
    }

    public func deleteChat(chatID: Int) async throws {
        _ = try await checked(LinkRequest(.DELETE, "/api/v1/chat/session/\(chatID)"))
    }

    /// Marks an answer as reported on the PC, or takes the report back (nil). A report replaces an earlier one, so sending
    /// it twice does no harm.
    public func reportAnswer(messageID: Int, report: AnswerReport?) async throws -> Reported {
        let path = "/api/v1/chat/message/\(messageID)/report"
        let response = try await send(try report.map { try .json(.PUT, path, $0) } ?? LinkRequest(.DELETE, path))
        let body: Data
        do { body = try await response.collect() } catch LinkError.noAnswer { throw APIError(.noAnswer, sent: true) }
        if response.isSuccess { return .done }
        // an older PC does not let a phone do this; any other 404 is about the answer
        if response.status == 405 { return .pcCannot }
        if response.status == 404 { return String(decoding: body, as: UTF8.self).contains("not-available-on-phone") ? .pcCannot : .gone }
        throw APIError(Problem.of(status: response.status, body: body), "\(response.status) \(String(decoding: body.prefix(200), as: UTF8.self))")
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
    /// The PC chooses among the user's languages (`languages=auto`); `uiLanguage` is the app's language and
    /// `phoneLanguages` those set on the phone ("fa,de"), both for a user who named none (docs/dictation-languages.md).
    /// A PC from before ignores the fields it does not know.
    public func transcribe(audio: Data, fileName: String, mimeType: String, uiLanguage: String?,
                           phoneLanguages: String) async throws -> Transcription {
        let hints = [("ui_language", uiLanguage ?? ""), ("phone_languages", phoneLanguages)].filter { !$0.1.isEmpty }
        let data = try await checked(.multipart("/api/v1/voice/transcribe", file: audio, fileName: fileName, mimeType: mimeType,
                                                fields: [("languages", "auto")] + hints))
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

    /// the reminder days of the next 30 days, without contents; nil from an older PC (404 `not-available-on-phone`)
    public func deadlinesAhead() async throws -> DeadlinesAhead? {
        do { return try await get("/api/v1/brief/ahead") } catch let error as APIError where error.detail.hasPrefix("404 ") { return nil }
    }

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
            do {
                for try await piece in response.body {
                    text.append(piece)
                    onText(text.text)
                }
            } catch LinkError.noAnswer {
                throw APIError(.noAnswer, sent: true)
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
    static func replay(status: Int, headers: HTTPHeaders, body: Data, channel: Channel, fingerprint: String?) -> LinkResponse {
        let (stream, continuation) = AsyncThrowingStream<Data, Error>.makeStream()
        continuation.yield(body)
        continuation.finish()
        return LinkResponse(status: status, headers: headers, body: stream, channel: channel, fingerprint: fingerprint)
    }
}

extension PhoneLink {
    /// whether a direct way is in use (tests, and the app's "Connected · away · direct")
    public var hasDirect: Bool { direct != nil }

    /// tests only: a direct way to this machine, which `useDirect` refuses (only public addresses)
    func setDirectForTesting(_ transport: DirectTransport) { direct = transport }

    /// tests only: home addresses that are not on this machine
    func setHomeForTesting(_ make: @escaping @Sendable (String) -> any Transport) { homeForTesting = make }

    /// tests only: the UDP way against a STUN stand-in and a PC on this machine
    func setUDPForTesting(_ config: UDPConfig) { udpConfig = config }

    /// tests only: idle connections of the direct UDP way
    var keptCount: Int { kept.count }

    /// tests only: the PC's ids at the relay as they are now
    var relayIDs: RelayIDs? { relay?.ids }

    /// tests only: the relay's address as it is now
    var relayURL: String? { relay?.base }

    /// tests only: the relay of relay/server.js on this machine (ws://, no TLS to the relay; the pinned TLS inside is
    /// the same), which the pairing code's checks refuse
    func setRelayForTesting(url: String, id: String, earlier: String? = nil) {
        relay = RelayIDs(current: id, earlier: earlier).map { RelayRoute(base: url, ids: $0, plainForTesting: true) }
    }
}

/// The idle connections of the direct UDP way. A response hands its connection back on the event loop, before its body
/// ends, so the next request finds it; a connection idle longer than the PC keeps it (30 s) is not used again.
final class KeptConnections: @unchecked Sendable {
    static let keptFor: TimeInterval = 25
    static let atMost = 4
    private let lock = NSLock()
    private var items: [(channel: Channel, fingerprint: String, since: Date)] = []
    private var open = false

    func setOpen(_ on: Bool) {
        let closing: [Channel] = lock.withLock {
            open = on
            if on { return [] }
            defer { items = [] }
            return items.map(\.channel)
        }
        for c in closing { c.close(promise: nil) }
    }

    func put(_ channel: Channel, fingerprint: String) {
        let taken = lock.withLock {
            guard open, channel.isActive, items.count < Self.atMost else { return false }
            items.append((channel, fingerprint, Date()))
            return true
        }
        if !taken { channel.close(promise: nil) }
    }

    func take() -> (channel: Channel, fingerprint: String)? {
        var stale: [Channel] = []
        let found: (channel: Channel, fingerprint: String)? = lock.withLock {
            while let k = items.popLast() {
                if k.channel.isActive && Date().timeIntervalSince(k.since) < Self.keptFor { return (k.channel, k.fingerprint) }
                stale.append(k.channel)
            }
            return nil
        }
        for c in stale { c.close(promise: nil) }
        return found
    }

    var count: Int { lock.withLock { items.count } }
}

extension Way {
    var isHome: Bool { if case .home = self { true } else { false } }
}

/// What came of a report: kept (or taken back), the PC is too old for it, or it has no such answer any more
public enum Reported: Equatable, Sendable { case done, pcCannot, gone }
