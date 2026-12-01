import SwiftUI

/// The microphone in the question field, held while speaking. VoiceOver: an action to start and one to end.
struct HoldToTalk: View {
    let dictation: DictationModel
    let pc: PCModel
    let release: () -> Void
    @GestureState private var held = false
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        let recording = dictation.state == .recording
        Image(systemName: "mic.fill")
            .font(.system(size: 17, weight: .semibold))
            .foregroundStyle(recording ? Color.white : Color.primary)
            .frame(width: 34, height: 34)
            .background(Circle().fill(recording ? Color.red : Color(.tertiarySystemFill)))
            .frame(width: 44, height: 44)
            .contentShape(.rect)
            .opacity(dictation.state == .transcribing ? 0.35 : 1)
            .gesture(DragGesture(minimumDistance: 0).updating($held) { _, state, _ in state = true })
            // also when the gesture is cut off (the screen changed): no recorder is left running
            .onChange(of: held) { _, held in if held { dictation.press(pc: pc) } else { release() } }
            .onChange(of: scenePhase) { _, phase in if phase != .active { dictation.cancel() } }
            .onDisappear { dictation.cancel() }
            .sensoryFeedback(.impact, trigger: recording)
            .accessibilityElement()
            .accessibilityAddTraits(.isButton)
            .accessibilityLabel(Text(recording ? "recording" : "hold_to_talk"))
            .accessibilityAction { if recording { release() } else { dictation.press(pc: pc) } }
    }
}
