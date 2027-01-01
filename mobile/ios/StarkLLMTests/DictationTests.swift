import AVFoundation
import Foundation
import StarkCore
import SwiftUI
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
        #expect(service.transcribed == ["dictation.m4a audio/mp4 \(PCModel.language ?? "") \(L.phoneLanguages()) 3"])
        #expect(!recorder.running)
    }

    /// the stand-in cannot see this: iOS itself refuses some modes together with recording
    @Test func iOSTakesTheMicrophonesMode() throws {
        try AVAudioSession.sharedInstance().setCategory(.record, mode: MicrophoneRecorder.mode)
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

    @Test func silenceThatCouldNotBeUnderstoodIsSaidSo() async {
        let service = FakeChat(), pc = model(service), dictation = DictationModel(recorder: FakeRecorder())
        service.heard = Transcription(text: "", empty: true, reason: "unclear")
        dictation.press()
        dictation.release(pc: pc) { _ in Issue.record("no text expected") }
        await until { dictation.state == .idle }
        #expect(pc.info == String(localized: "dictation_unclear") && dictation.offer == nil)
        service.heard = Transcription(text: "", empty: true, reason: "no_speech")
        dictation.press()
        dictation.release(pc: pc) { _ in }
        await until { dictation.state == .idle }
        #expect(pc.info == String(localized: "dictation_empty_ios"))
    }

    @Test func theLanguagesOfThePhoneAreSentAsCodes() {
        #expect(L.phoneLanguages(["fa-DE", "de-DE", "en-DE", "de-AT", "zh-Hans-DE", "pt-BR"]) == "fa,de,en,zh,pt")
        #expect(L.phoneLanguages([]).isEmpty)
        let many = "ar cs da de el en es fa fi fr he hi hu it".split(separator: " ").map(String.init)
        #expect(L.phoneLanguages(many) == many.prefix(12).joined(separator: ","))
        #expect(!L.phoneLanguages().isEmpty)
    }

    /// "Written down as ..." whenever the PC names another language, also when it was sure; never without one
    @Test(arguments: [(false, false, ["de"], true), (true, false, ["de"], true), (false, true, ["de"], true), (true, false, [], false)])
    func theOtherLanguageIsOfferedAfterEveryDictation(uncertain: Bool, outside: Bool, others: [String], offered: Bool) async {
        let service = FakeChat(), pc = model(service), dictation = DictationModel(recorder: FakeRecorder())
        service.heard = Transcription(text: "how much", language: "en", uncertain: uncertain, outside: outside, alternatives: others, id: "r1")
        dictation.press()
        dictation.release(pc: pc) { _ in }
        await until { dictation.state == .idle }
        #expect((dictation.offer != nil) == offered && dictation.last?.id == "r1")
    }

    @Test func changeReplacesTheDictatedTextAndKeepsWhatWasTyped() async {
        let service = FakeChat(), pc = model(service), dictation = DictationModel(recorder: FakeRecorder())
        service.heard = Transcription(text: "how much", language: "en", uncertain: true, alternatives: ["de"], id: "r1")
        var text = "Please:"
        dictation.press()
        dictation.release(pc: pc) { text = DictationModel.joined(text, $0) }
        await until { dictation.offer != nil }
        text += " now"
        dictation.change(to: "de", pc: pc) { text = Transcription.replaced(in: text, before: $0, after: $1) }
        await until { !dictation.changing }
        #expect(text == "Please: wie viel now" && dictation.offer == nil && service.dictationCalls == ["again r1 de"])
        // sent with the dictated words: they count
        dictation.sent(text, pc: pc)
        await until { service.dictationCalls.count == 2 }
        #expect(service.dictationCalls.last == "done r1 true" && dictation.last == nil)
    }

    /// with very large text the languages stand in the page: in the bar they would push the field behind the keyboard
    @Test(arguments: [(DynamicTypeSize.large, true), (.accessibility5, false)])
    func theLanguagesDoNotPushTheFieldAwayWithVeryLargeText(size: DynamicTypeSize, inBar: Bool) async {
        let service = FakeChat(), pc = model(service), dictation = DictationModel(recorder: FakeRecorder())
        func height() -> CGFloat {
            UIHostingController(rootView: InputBar(pc: pc, workspace: nil, text: .constant("how much"), answering: false, send: {}, stop: {},
                                                   dictation: dictation).environment(\.dynamicTypeSize, size))
                .sizeThatFits(in: CGSize(width: 351, height: CGFloat.infinity)).height
        }
        let before = height()
        service.heard = Transcription(text: "how much", language: "en", uncertain: true, alternatives: ["de", "fa"], id: "r1")
        dictation.press()
        dictation.release(pc: pc) { _ in }
        await until { dictation.offer != nil && dictation.state == .idle }
        #expect((height() > before + 20) == inBar)
    }

    @Test func aRecordingThePCNoLongerHasIsSaidAndTheOfferGoes() async {
        let service = FakeChat(), pc = model(service), dictation = DictationModel(recorder: FakeRecorder())
        service.heard = Transcription(text: "how much", language: "en", outside: true, alternatives: ["de"], id: "r1")
        service.again = .failure(APIError(.server, "410 {\"detail\":\"gone\"}"))
        dictation.press()
        dictation.release(pc: pc) { _ in }
        await until { dictation.offer != nil }
        var text = "how much"
        dictation.change(to: "de", pc: pc) { text = Transcription.replaced(in: text, before: $0, after: $1) }
        await until { !dictation.changing }
        #expect(pc.info == String(localized: "dictation_gone") && dictation.offer == nil && text == "how much")
    }

    @Test func aRewrittenQuestionDoesNotCountForTheLanguage() async {
        let service = FakeChat(), pc = model(service), dictation = DictationModel(recorder: FakeRecorder())
        service.heard = Transcription(text: "how much do I have to pay", language: "en", id: "r2")
        dictation.press()
        dictation.release(pc: pc) { _ in }
        await until { dictation.state == .idle }
        dictation.sent("When is the rent due?", pc: pc)
        await until { service.dictationCalls == ["done r2 false"] }
        #expect(Transcription.kept(question: "How much, do I have to pay?", dictated: "how much do I have to pay"))
        #expect(Transcription.kept(question: "how much do I pay", dictated: "how much do I have to pay"))
        #expect(!Transcription.kept(question: "how much", dictated: "how much do I have to pay"))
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
