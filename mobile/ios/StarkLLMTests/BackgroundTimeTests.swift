import Testing
import UIKit
@testable import StarkLLM

@MainActor struct BackgroundTimeTests {
    final class System {
        var over: (@MainActor @Sendable () -> Void)?
        var ended: [Int] = []
    }

    private func time(_ system: System, id: Int = 7) -> BackgroundTime {
        BackgroundTime("answer", begin: { _, over in system.over = over; return UIBackgroundTaskIdentifier(rawValue: id) },
                       end: { system.ended.append($0.rawValue) })
    }

    /// kept past its end, the system closes the whole app instead of pausing it
    @Test func isGivenBackWhenItRunsOutAndOnlyOnce() {
        let system = System()
        let time = time(system)
        #expect(system.ended.isEmpty)
        system.over?()
        #expect(system.ended == [7])
        time.end()
        #expect(system.ended == [7])
    }

    @Test func isGivenBackWhenTheWorkIsDone() {
        let system = System()
        let time = time(system)
        time.end()
        system.over?()
        #expect(system.ended == [7])
    }

    @Test func nothingIsGivenBackWhenThereWasNone() {
        let system = System()
        time(system, id: UIBackgroundTaskIdentifier.invalid.rawValue).end()
        #expect(system.ended.isEmpty)
    }
}
