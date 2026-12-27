import Foundation
import NIOCore
import NIOHTTP1

/// One HTTP/1.1 request to the PC's phone link
public struct LinkRequest: Sendable {
    public var method: HTTPMethod
    public var path: String
    public var headers: [(String, String)]
    public var body: Data?
    /// a file sent between `body` and `tail`, read in pieces (an upload of 100 MB is never whole in memory)
    public var file: URL?
    public var tail: Data?
    /// how much of the file went out, 0...1
    public var onProgress: (@Sendable (Double) -> Void)?

    public init(_ method: HTTPMethod, _ path: String, headers: [(String, String)] = [], body: Data? = nil) {
        self.method = method
        self.path = path
        self.headers = headers
        self.body = body
    }

    public static func json(_ method: HTTPMethod, _ path: String, _ value: some Encodable) throws -> LinkRequest {
        LinkRequest(method, path, headers: [("Content-Type", "application/json")], body: try JSONEncoder().encode(value))
    }

    /// A multipart form with one file and plain fields (upload, dictation), as OkHttp's MultipartBody.FORM
    public static func multipart(_ path: String, file: Data, fileName: String, mimeType: String,
                                 fields: [(String, String)] = []) -> LinkRequest {
        let boundary = "starkllm-" + UUID().uuidString
        var body = Data()
        func add(_ s: String) { body.append(Data(s.utf8)) }
        for (name, value) in fields {
            add("--\(boundary)\r\nContent-Disposition: form-data; name=\"\(name)\"\r\n\r\n\(value)\r\n")
        }
        let safeName = fileName.replacingOccurrences(of: "\"", with: "%22").replacingOccurrences(of: "\r", with: "")
            .replacingOccurrences(of: "\n", with: "")
        add("--\(boundary)\r\nContent-Disposition: form-data; name=\"file\"; filename=\"\(safeName)\"\r\nContent-Type: \(mimeType)\r\n\r\n")
        body.append(file)
        add("\r\n--\(boundary)--\r\n")
        return LinkRequest(.POST, path, headers: [("Content-Type", "multipart/form-data; boundary=\(boundary)")], body: body)
    }
}

extension LinkRequest {
    /// the same form with a file from disk, sent in pieces
    public static func upload(_ path: String, file: URL, fileName: String, mimeType: String,
                              onProgress: (@Sendable (Double) -> Void)? = nil) -> LinkRequest {
        let mark = Data("\u{0}file\u{0}".utf8)
        var request = multipart(path, file: mark, fileName: fileName, mimeType: mimeType)
        if let body = request.body, let r = body.range(of: mark) {
            request.body = body.subdata(in: body.startIndex..<r.lowerBound)
            request.tail = body.subdata(in: r.upperBound..<body.endIndex)
        }
        request.file = file
        request.onProgress = onProgress
        return request
    }

    /// the size of the whole body
    func contentLength() throws -> Int {
        var n = (body?.count ?? 0) + (tail?.count ?? 0)
        if let file {
            // the size only (no file dates: those would need a reason in the privacy manifest)
            guard let size = try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize else { throw LinkError.fileUnreadable }
            n += size
        }
        return n
    }

    static let piece = 256 * 1024
}

/// The PC's answer: the status and headers at once, the body as it arrives (an answer of the model streams in).
public struct LinkResponse: Sendable {
    public let status: Int
    public let headers: HTTPHeaders
    public let body: AsyncThrowingStream<Data, Error>
    let channel: Channel
    /// of the certificate the PC showed on this connection
    var fingerprint: String?

    public var isSuccess: Bool { (200..<300).contains(status) }

    /// "Stop": closes the connection, which ends the answer on both sides
    public func cancel() { channel.close(promise: nil) }

    /// the whole body, at most `limit` bytes
    public func collect(limit: Int = 8 << 20) async throws -> Data {
        var all = Data()
        for try await part in body {
            all.append(part)
            if all.count > limit { cancel(); throw LinkError.tooLarge }
        }
        // the stream of a cancelled task just ends: that is not the whole body
        if Task.isCancelled { cancel(); throw CancellationError() }
        return all
    }
}

public enum LinkError: Error, Sendable {
    case tooLarge
    case closed
    /// the relay did not connect the PC: off, not allowed away from home, or not running
    case relayRefused(String)
    /// the relay knows no PC with this id that is online (404)
    case relayUnknownPC
    /// the PC said no to a direct connection (or the key expired)
    case directRefused(String)
    /// the file to send cannot be read (any more), e.g. the device was locked: the PC is not to blame, nothing is tried again
    case fileUnreadable
    /// the PC said nothing for too long
    case noAnswer
}

/// The end of the pipeline: hands the response head to `head` and its body to the stream.
final class ResponseHandler: ChannelInboundHandler, RemovableChannelHandler, @unchecked Sendable {
    typealias InboundIn = HTTPClientResponsePart

    private let head: EventLoopPromise<HTTPResponseHead>
    private let continuation: AsyncThrowingStream<Data, Error>.Continuation
    private let reads: Bool
    private let readTimeout: TimeAmount
    private let answerTimeout: TimeAmount
    private let outcome: PinOutcome
    /// the direct UDP way: after the whole answer the connection is handed back for the next request, unless the PC
    /// said it closes it
    private let onIdle: (@Sendable (Channel) -> Void)?
    private var closes = false
    private var gotHead = false
    private var ended = false
    private var last = NIODeadline.now()
    private var timer: Scheduled<Void>?

    /// `readTimeout`: the longest silence of the PC while it answers a read (between any two pieces, not the whole
    /// answer) and during the TLS handshake. Where the model works, the answer may take five minutes to
    /// begin; `answerTimeout`: the longest silence after that. The PC ends an answer itself when its engine says nothing
    /// for six minutes, so a longer silence means that the connection is dead: the answer must not stay "being written".
    init(head: EventLoopPromise<HTTPResponseHead>, continuation: AsyncThrowingStream<Data, Error>.Continuation,
         reads: Bool, readTimeout: TimeAmount, answerTimeout: TimeAmount = .minutes(7), outcome: PinOutcome, onIdle: (@Sendable (Channel) -> Void)? = nil) {
        self.onIdle = onIdle
        self.head = head
        self.continuation = continuation
        self.reads = reads
        self.readTimeout = readTimeout
        self.answerTimeout = answerTimeout
        self.outcome = outcome
    }

    func handlerAdded(context: ChannelHandlerContext) {
        last = .now()
        watch(context, for: readTimeout)
    }

    func handlerRemoved(context: ChannelHandlerContext) { timer?.cancel() }

    /// something went out or came in (on the channel's event loop)
    func touch() { last = .now() }

    private func watch(_ context: ChannelHandlerContext, for time: TimeAmount) {
        let bound = NIOLoopBound(context, eventLoop: context.eventLoop)
        timer = context.eventLoop.scheduleTask(in: time) { [self] in
            guard !ended else { return }
            let limit = reads || !outcome.wasVerified ? readTimeout : gotHead ? answerTimeout : .minutes(5)
            let quiet = NIODeadline.now() - last
            guard quiet >= limit else { return watch(bound.value, for: limit - quiet) }
            if outcome.wasVerified { outcome.silent() }
            fail(LinkError.noAnswer)
            bound.value.close(promise: nil)
        }
    }

    func channelRead(context: ChannelHandlerContext, data: NIOAny) {
        touch()
        switch unwrapInboundIn(data) {
        case .head(let h):
            gotHead = true
            closes = h.headers[canonicalForm: "connection"].contains { $0.lowercased() == "close" } || h.version != .http1_1
            head.succeed(h)
        case .body(var buffer):
            if let bytes = buffer.readBytes(length: buffer.readableBytes) { continuation.yield(Data(bytes)) }
        case .end:
            ended = true
            if let onIdle, !closes {
                // handed back before the body ends, so the next request finds the connection
                timer?.cancel()
                let channel = context.channel
                context.pipeline.syncOperations.removeHandler(context: context, promise: nil)
                onIdle(channel)
                continuation.finish()
            } else {
                continuation.finish()
                context.close(promise: nil)
            }
        }
    }

    func errorCaught(context: ChannelHandlerContext, error: Error) {
        fail(error)
        context.close(promise: nil)
    }

    func channelInactive(context: ChannelHandlerContext) {
        fail(LinkError.closed)
        context.fireChannelInactive()
    }

    private func fail(_ error: Error) {
        if !gotHead { gotHead = true; head.fail(error) }
        if !ended { ended = true; continuation.finish(throwing: error) }
    }
}

/// Text that streams in: UTF-8 is decoded as far as it is complete (a character can be split between two pieces).
public struct UTF8Stream: Sendable {
    private var pending = Data()
    public private(set) var text = ""

    public init() {}

    public mutating func append(_ data: Data) {
        pending.append(data)
        // a UTF-8 character is at most 4 bytes: try the whole buffer, then up to 3 bytes less
        for cut in 0...min(3, pending.count) {
            if let s = String(data: pending.prefix(pending.count - cut), encoding: .utf8) {
                text += s
                pending = Data(pending.suffix(cut))
                return
            }
        }
        // not UTF-8 at all (more than one character's bytes and none decodes): shown as U+FFFD, not kept forever
        if pending.count > 4 {
            text += String(decoding: pending, as: UTF8.self)
            pending = Data()
        }
    }

    /// the end: bytes that never became a character are shown as U+FFFD
    public mutating func finish() {
        if !pending.isEmpty { text += String(decoding: pending, as: UTF8.self) }
        pending = Data()
    }
}
