import Foundation
import Testing
@testable import StarkLLM

struct GuideTests {
    /// in every language a topic is a list of several lines, each shown with its own mark
    @Test(arguments: LocalizationTests.languages)
    func everyTopicIsAList(language: String) throws {
        let path = try #require(Bundle.main.path(forResource: language, ofType: "lproj"))
        let bundle = try #require(Bundle(path: path))
        for topic in GuideView.Topic.allCases {
            #expect(bundle.localizedString(forKey: topic.titleKey, value: "", table: nil) != topic.titleKey, "\(language) \(topic): no title")
            let text = bundle.localizedString(forKey: topic.textKey, value: "", table: nil)
            let lines = GuideView.lines(text)
            #expect(lines.count >= 3, "\(language) \(topic)")
            #expect(text.components(separatedBy: "• ").count == lines.count + 1, "\(language) \(topic): a line without its mark")
            #expect(lines.allSatisfy { !$0.contains("•") && $0.count > 10 }, "\(language) \(topic)")
            // right to left from the first letter, also in a line that starts with a Latin word
            if ["ar", "fa"].contains(language) { #expect(lines.allSatisfy { $0.hasPrefix("\u{200F}") }, "\(language) \(topic)") }
        }
    }
}
