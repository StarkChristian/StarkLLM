import XCTest

/// Latin text in a right-to-left app (#652, found on Android): an English answer keeps its list markers on the left, a
/// source named 07_rechnung_de.txt reads in that order, a title ending in "?" keeps the mark at its end. The demo's
/// English chat (-StarkDemoLatin) in Persian and Arabic; the pictures are for the eye, the checks for the text. Not part
/// of CI (scheme StarkLLMAudit). RTL_LANG: fa (default) or ar.
@MainActor
final class RTLLatinTests: XCTestCase {
    private let app = XCUIApplication()
    private var language: String { ProcessInfo.processInfo.environment["RTL_LANG"] ?? "fa" }
    private let title = "Which deadlines are coming up?"

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoLatin", "YES",
                               "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = ProcessInfo.processInfo.environment["RTL_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
    }

    func testEnglishChatInARightToLeftApp() {
        app.launch()
        let recent = app.buttons.matching(NSPredicate(format: "label CONTAINS %@", title)).firstMatch
        _ = app.buttons["new_chat_button"].waitForExistence(timeout: 15)
        // under "Recent": scrolled into the upper part of the screen, clear of the ask bar (the tab bar shrinks meanwhile)
        for _ in 0..<8 where !recent.exists || !recent.isHittable || recent.frame.maxY > app.frame.height * 0.7 { app.swipeUp() }
        XCTAssert(recent.exists, "the English chat is not listed on Home")
        // the title as a whole, in its order: the question mark at its end
        XCTAssert(plain(recent.label).hasPrefix(title), "the title reads \(recent.label)")
        shot("1-home")
        recent.tap()
        let source = app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'rechnung' AND NOT (label CONTAINS 'contract')")).firstMatch
        XCTAssert(source.waitForExistence(timeout: 10), "no source chip")
        XCTAssert(plain(source.label).hasPrefix("07_rechnung_de.txt"), "the source reads \(source.label)")
        XCTAssert(app.navigationBars.staticTexts[title].exists || app.navigationBars[title].exists
                  || app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'deadlines'")).firstMatch.exists, "no title")
        shot("2-chat")
        // a tap on the document shows what the answer was written from
        app.buttons.matching(identifier: "source").firstMatch.tap()
        sleep(1)
        shot("3-sources")
        let passage = app.descendants(matching: .any).matching(identifier: "passage").firstMatch
        for _ in 0..<8 where !passage.waitForExistence(timeout: 1) { app.swipeUp(velocity: .slow) }
        XCTAssert(passage.exists, "no passage in the sheet")
        shot("4-passage")
    }

    /// the label without the direction marks and isolates the app puts in
    private func plain(_ s: String) -> String {
        String(String.UnicodeScalarView(s.unicodeScalars.filter { ![0x200E, 0x200F, 0x2066, 0x2067, 0x2068, 0x2069].contains($0.value) }))
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = "\(language)-\(name)"
        a.lifetime = .keepAlways
        add(a)
    }
}
