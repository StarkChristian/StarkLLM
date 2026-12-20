import Foundation
import Observation
import StarkCore
import UIKit

/// Hold to talk: the recording goes to the PC's speech model when the button is let go, and its text into the field
@MainActor @Observable
final class DictationModel {
    enum State: Equatable { case idle, recording, transcribing }

    private(set) var state: State = .idle
    var denied = false
    /// the last dictated text whose recording the PC keeps: told to the PC when the question is sent
    private(set) var last: Transcription?
    /// "Written down as ...", with the other languages; nil when nothing is offered
    private(set) var offer: Transcription?
    /// the recording is being written down in another language
    private(set) var changing = false
    private let recorder: Recorder

    init(recorder: Recorder = MicrophoneRecorder()) { self.recorder = recorder }

    /// the button is held. The first time iOS asks for the microphone; the recording then starts with the next hold.
    func press(pc: PCModel? = nil) {
        guard state == .idle else { return }
        switch recorder.allowed {
        case true?:
            if recorder.start() { state = .recording } else { pc?.info = String(localized: "dictation_unavailable") }
        case false?: denied = true
        case nil: Task { if await !recorder.askPermission() { denied = true } }
        }
    }

    /// the button is let go: `onText` gets what the PC understood
    func release(pc: PCModel, onText: @escaping (String) -> Void) {
        guard state == .recording else { return }
        guard let audio = recorder.stop() else {
            state = .idle
            // VoiceOver starts and ends it with two actions, nothing is held
            pc.info = String(localized: UIAccessibility.isVoiceOverRunning ? "dictation_empty_ios" : "hold_to_talk")
            return
        }
        state = .transcribing
        pc.transcribing = true
        pc.notice = nil
        pc.info = nil
        Task {
            do {
                // the PC chooses among the user's languages; the app's and the phone's are only hints for one who named none
                let heard = try await pc.service.transcribe(audio: audio, fileName: MicrophoneRecorder.fileName,
                                                            mimeType: MicrophoneRecorder.mimeType, uiLanguage: PCModel.language,
                                                            phoneLanguages: L.phoneLanguages())
                if heard.text.isEmpty {
                    pc.info = String(localized: heard.reason == "unclear" ? "dictation_unclear" : "dictation_empty_ios")
                } else {
                    // a recording before it that was not sent: the PC forgets it, and it does not count
                    if let old = last?.id, old != heard.id { done(old, kept: false, pc: pc) }
                    last = heard.id == nil ? nil : heard
                    offer = heard.offersChange ? heard : nil
                    onText(heard.text)
                }
            } catch {
                pc.failed(error)
            }
            pc.transcribing = false
            state = .idle
        }
    }

    /// "Change to ...": the same recording in another language. `replace` gets the old and the new text.
    func change(to language: String, pc: PCModel, replace: @escaping (String, String) -> Void) {
        guard let shown = offer, let id = shown.id, !changing else { return }
        changing = true
        Task {
            do {
                let again = try await pc.service.transcribeAgain(id: id, language: language)
                if again.text.isEmpty {
                    pc.info = String(localized: again.reason == "unclear" ? "dictation_unclear" : "dictation_empty_ios")
                } else {
                    replace(shown.text, again.text)
                    last = Transcription(text: again.text, language: again.language ?? language, id: id)
                }
                offer = nil
            } catch let error as APIError where error.detail.hasPrefix("410") {
                pc.info = String(localized: "dictation_gone")
                offer = nil
                last = nil
            } catch {
                pc.failed(error)
            }
            changing = false
        }
    }

    /// "Keep": the line goes; the recording stays with the PC until the question is sent
    func keep() { offer = nil }

    /// The question goes out: the PC forgets the recording. It counts for the language only when the dictated words
    /// are still (mostly) in the question.
    func sent(_ question: String, pc: PCModel) {
        guard let shown = last, let id = shown.id else { return }
        last = nil
        offer = nil
        done(id, kept: Transcription.kept(question: question, dictated: shown.text), pc: pc)
    }

    private func done(_ id: String, kept: Bool, pc: PCModel) {
        let service = pc.service
        Task { try? await service.dictationDone(id: id, kept: kept) }    // its errors do not matter
    }

    /// a language's name in the app's language
    static func name(of code: String) -> String { Locale.current.localizedString(forLanguageCode: code) ?? code }

    /// the screen or the app was left while the button was held: nothing is sent
    func cancel() {
        guard state == .recording else { return }
        _ = recorder.stop()
        state = .idle
    }

    /// what was in the field, then the dictated text
    static func joined(_ before: String, _ text: String) -> String {
        [before.trimmingCharacters(in: .whitespacesAndNewlines), text].filter { !$0.isEmpty }.joined(separator: " ")
    }
}
