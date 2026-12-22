import XCTest

/// The sources of an answer in the demo: a document with its passage, and one that the PC sent as a name only. MENU_LANG
/// and MENU_SIZE as in SideMenuTests. Not part of CI.
@MainActor
final class SourceSheetTests: XCTestCase {
    private let app = XCUIApplication()
    private var language: String { ProcessInfo.processInfo.environment["MENU_LANG"] ?? "en" }

    func testSourcesOfAnAnswer() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-ask.workspace.demo", "1", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = ProcessInfo.processInfo.environment["MENU_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        app.launch()
        app.openMenu()
        let chat = app.buttons.matching(identifier: "menu_chat").firstMatch
        XCTAssert(chat.waitForExistence(timeout: 15), "no chat in the menu")
        chat.tap()
        let sources = app.buttons.matching(identifier: "source")
        XCTAssert(sources.firstMatch.waitForExistence(timeout: 10), "no documents under the answer")
        for _ in 0..<12 where !sources.element(boundBy: 1).isHittable { app.swipeUp(velocity: .slow) }
        shot("1-answer")
        sources.element(boundBy: 0).tap()
        XCTAssert(app.descendants(matching: .any)["passage"].firstMatch.waitForExistence(timeout: 5), "no passage")
        sleep(1)
        shot("2-sources")
        app.navigationBars.buttons.firstMatch.tap()
        sleep(1)
        // the second has no passage: its name is still there
        sources.element(boundBy: 1).tap()
        XCTAssert(app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'contract.pdf'")).firstMatch.waitForExistence(timeout: 5), "an empty page")
        sleep(1)
        shot("3-name-only")
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = "\(language)-\(name)"
        a.lifetime = .keepAlways
        add(a)
    }
}
