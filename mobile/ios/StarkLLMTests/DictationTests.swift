import AVFoundation
import Foundation
import StarkCore
import Testing
@testable import StarkLLM

/// Dictation against a stand-in for the microphone and the PC
@MainActor
struct DictationTests {
    @Test func theRecordingBecomesTextInTheField() async {
        let (service, recorder) = (FakeChat(), FakeRecorder())
        let pc = model(service), dictation = DictationModel(recorder: recorder)
        dictation.press()
        #expect(dictation.state == .recording)
        var text = "Please:"
        dictation.release(pc: pc) { text = DictationModel.joined(text, $0) }
        #expect(dictation.state == .transcribing)
        await until { dictation.state == .idle }
        #expect(text == "Please: how much")
        #expect(service.transcribed == ["dictation.m4a audio/mp4 \(PCModel.language ?? "") 3"])
        #expect(!recorder.running)
    }

    @Test func aTapIsNotARecording() {
        let recorder = FakeRecorder()
        recorder.audio = nil
        let service = FakeChat(), pc = model(service), dictation = DictationModel(recorder: recorder)
        dictation.press()
        dictation.release(pc: pc) { _ in }
        #expect(dictation.state == .idle && pc.info == String(localized: "hold_to_talk") && service.transcribed.isEmpty)
    }

    @Test func leavingWhileHoldingSendsNothing() {
        let service = FakeChat(), recorder = FakeRecorder()
        let dictation = DictationModel(recorder: recorder)
        dictation.press()
        dictation.cancel()
        dictation.release(pc: model(service)) { _ in }
        #expect(dictation.state == .idle && !recorder.running && service.transcribed.isEmpty)
    }

    @Test func withoutPermissionNothingIsRecorded() async {
        let recorder = FakeRecorder()
        recorder.allowed = nil
        recorder.answer = false
        let dictation = DictationModel(recorder: recorder)
        dictation.press()
        await until { dictation.denied }
        recorder.allowed = false
        dictation.denied = false
        dictation.press()
        #expect(dictation.denied && dictation.state == .idle && recorder.starts == 0)
    }

    @Test func aMicrophoneThatIsBusyIsSaid() {
        let recorder = FakeRecorder(), service = FakeChat()
        recorder.busy = true
        let pc = model(service), dictation = DictationModel(recorder: recorder)
        dictation.press(pc: pc)
        #expect(dictation.state == .idle && pc.info == String(localized: "dictation_unavailable"))
        dictation.release(pc: pc) { _ in Issue.record("no text expected") }
        #expect(service.transcribed.isEmpty && pc.info == String(localized: "dictation_unavailable"))
    }

    @Test func theFirstHoldOnlyAsks() async {
        let recorder = FakeRecorder()
        recorder.allowed = nil
        let dictation = DictationModel(recorder: recorder)
        dictation.press()
        await until { recorder.asked == 1 }
        #expect(recorder.starts == 0 && dictation.state == .idle && !dictation.denied)
    }

    @Test func nothingUnderstoodAndProblemsAreSaid() async {
        let service = FakeChat(), recorder = FakeRecorder()
        service.transcript = ""
        let pc = model(service), dictation = DictationModel(recorder: recorder)
        dictation.press()
        dictation.release(pc: pc) { _ in Issue.record("no text expected") }
        await until { dictation.state == .idle }
        #expect(pc.info == String(localized: "dictation_empty_ios"))
        service.askFails = .unreachable
        dictation.press()
        dictation.release(pc: pc) { _ in Issue.record("no text expected") }
        await until { dictation.state == .idle }
        #expect(pc.notice == String(localized: "error_unreachable_ios"))
    }

    /// the settings of the recorder are ones iOS can encode, and the file is an MP4 container
    @Test func theFormatCanBeWritten() throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent("\(UUID().uuidString).m4a")
        defer { try? FileManager.default.removeItem(at: url) }
        do {
            let file = try AVAudioFile(forWriting: url, settings: MicrophoneRecorder.settings)
            let buffer = try #require(AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: 16_000))
            buffer.frameLength = 16_000
            try file.write(from: buffer)
        }
        let data = try Data(contentsOf: url)
        #expect(data.count > 100 && data[4..<8] == Data("ftyp".utf8))
    }

    private func model(_ service: FakeChat) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }
}

@MainActor
final class FakeRecorder: Recorder {
    var allowed: Bool? = true
    var answer = true
    var audio: Data? = Data([1, 2, 3])
    var starts = 0
    var busy = false
    var asked = 0
    var running = false

    func askPermission() async -> Bool {
        asked += 1
        return answer
    }
    func start() -> Bool {
        starts += 1
        running = !busy
        return !busy
    }
    func stop() -> Data? {
        running = false
        return audio
    }
}
