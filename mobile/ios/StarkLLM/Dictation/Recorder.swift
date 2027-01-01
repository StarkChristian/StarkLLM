import AVFoundation
import Foundation
import OSLog

/// The microphone, only while the button is held; the tests use a stand-in
@MainActor
protocol Recorder: AnyObject {
    /// nil: not asked yet
    var allowed: Bool? { get }
    func askPermission() async -> Bool
    /// false: the microphone cannot be used now (another app has it, a call)
    func start() -> Bool
    /// the recording, or nil when it was too short (a tap, not a hold) or failed. Always releases the microphone.
    func stop() -> Data?
}

/// AAC in .m4a, mono: what iOS can record and the PC's decoder reads (docs/ios-companion-plan.md, 1)
@MainActor
final class MicrophoneRecorder: Recorder {
    static let fileName = "dictation.m4a"
    static let mimeType = "audio/mp4"
    static let settings: [String: any Sendable] = [
        AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 16_000.0, AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 32_000,
    ]
    /// shorter is a tap, not a hold
    static let shortest: TimeInterval = 0.6
    /// the recording stops by itself (far below the PC's 25 MB)
    static let longest: TimeInterval = 300

    /// .spokenAudio is only for playing: with .record an iPhone refuses it (error -50), so nothing was ever recorded
    static let mode = AVAudioSession.Mode.default
    private static let log = Logger(subsystem: "com.starkllm.app", category: "dictation")

    private var recorder: AVAudioRecorder?
    private var started = Date()
    private let file = FileManager.default.temporaryDirectory.appendingPathComponent("dictation-\(UUID().uuidString).m4a")

    var allowed: Bool? {
        switch AVAudioApplication.shared.recordPermission {
        case .granted: true
        case .denied: false
        default: nil
        }
    }

    func askPermission() async -> Bool { await AVAudioApplication.requestRecordPermission() }

    func start() -> Bool {
        _ = stop()      // a recording that was not ended
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.record, mode: Self.mode)
            try session.setActive(true)
            let r = try AVAudioRecorder(url: file, settings: Self.settings)
            guard r.record(forDuration: Self.longest) else { throw CocoaError(.fileWriteUnknown) }
            recorder = r
            started = Date()
            return true
        } catch {
            // the person reads one message for every reason; the code tells a call from a fault of the app
            let reason = error as NSError
            Self.log.error("no recording: \(reason.domain, privacy: .public) \(reason.code)")
            release()
            return false
        }
    }

    func stop() -> Data? {
        guard let r = recorder else { return nil }
        recorder = nil
        r.stop()
        let data = Date().timeIntervalSince(started) >= Self.shortest ? try? Data(contentsOf: file) : nil
        release()
        return data?.isEmpty == false ? data : nil
    }

    private func release() {
        try? FileManager.default.removeItem(at: file)
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
}
