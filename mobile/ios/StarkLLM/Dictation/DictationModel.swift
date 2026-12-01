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
        pc.notice = nil
        pc.info = nil
        Task {
            do {
                let text = try await pc.service.transcribe(audio: audio, fileName: MicrophoneRecorder.fileName,
                                                           mimeType: MicrophoneRecorder.mimeType, language: PCModel.language)
                if text.isEmpty { pc.info = String(localized: "dictation_empty_ios") } else { onText(text) }
            } catch {
                pc.failed(error)
            }
            state = .idle
        }
    }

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
