import SwiftUI
import Testing
@testable import StarkLLM

/// Notes, file names and waiting questions are cut after a few lines, but not with the accessibility text sizes
@MainActor struct TextLinesTests {
    private func height(_ words: Int, _ size: DynamicTypeSize) -> CGFloat {
        let text = Text(verbatim: Array(repeating: "Rechnung", count: words).joined(separator: " ")).lines(3).fixedSize(horizontal: false, vertical: true)
        return UIHostingController(rootView: text.dynamicTypeSize(size)).sizeThatFits(in: CGSize(width: 320, height: 10_000)).height
    }

    @Test(arguments: [DynamicTypeSize.large, .xxxLarge]) func theUsualSizesKeepTheLimit(size: DynamicTypeSize) {
        #expect(height(60, size) == height(90, size))
    }

    @Test(arguments: [DynamicTypeSize.accessibility1, .accessibility5]) func veryLargeTextIsShownToItsEnd(size: DynamicTypeSize) {
        #expect(height(90, size) > height(60, size) * 1.3)
    }
}
