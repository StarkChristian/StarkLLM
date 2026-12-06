import StarkCore
import SwiftUI
import Testing
@testable import StarkLLM

/// The round buttons of the question bar grow with the text size, but not without end
@MainActor struct TextSizeTests {
    private let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: FakeChat(),
                             prefs: UserDefaults(suiteName: UUID().uuidString)!)

    private func width(_ view: some View, _ size: DynamicTypeSize) -> CGFloat {
        UIHostingController(rootView: view.dynamicTypeSize(size)).sizeThatFits(in: CGSize(width: 400, height: 400)).width
    }

    @Test func theMicrophoneGrowsWithTheTextUpToALimit() {
        let mic = HoldToTalk(dictation: DictationModel(recorder: FakeRecorder()), pc: pc) {}
        let normal = width(mic, .large), bigger = width(mic, .xxxLarge), largest = width(mic, .accessibility5)
        #expect(normal == 44)
        #expect(bigger > normal)
        #expect(largest <= 44 * 1.6 + 0.5 && largest > bigger)
    }

    @Test func nothingIsSmallerThanUsualWithSmallText() {
        let mic = HoldToTalk(dictation: DictationModel(recorder: FakeRecorder()), pc: pc) {}
        #expect(width(mic, .xSmall) == 44)
    }
}
