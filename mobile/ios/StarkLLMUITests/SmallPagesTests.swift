import XCTest

/// Figures read from a picture, the summary of a document as a source, and the way from This PC to Privacy, in the demo.
/// MENU_LANG and MENU_SIZE as in SideMenuTests. Not part of CI.
@MainActor
final class SmallPagesTests: XCTestCase {
    private let app = XCUIApplication()
    private var language: String { ProcessInfo.processInfo.environment["MENU_LANG"] ?? "en" }

    override func setUp() async throws {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoPhoto", "YES", "-ask.workspace.demo", "1", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = ProcessInfo.processInfo.environment["MENU_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        app.launch()
        app.openMenu()
    }

    func testFiguresFromAPicture() {
        let chat = app.buttons.matching(identifier: "menu_chat").firstMatch
        XCTAssert(chat.waitForExistence(timeout: 15), "no chat in the menu")
        chat.tap()
        let note = app.descendants(matching: .any).matching(identifier: "photo_check")
        XCTAssert(note.firstMatch.waitForExistence(timeout: 10), "no line under the answer")
        XCTAssertEqual(note.count, 1)
        for _ in 0..<12 where !note.firstMatch.isHittable { app.swipeUp(velocity: .slow) }
        shot("1-answer")
        // the last one: with very large text the first lies half under the title bar
        let sources = app.buttons.matching(identifier: "source")
        sources.element(boundBy: sources.count - 1).tap()
        sleep(2)
        shot("2-sources")
        XCTAssertGreaterThan(note.count, 1, "no line on the sources page")
    }

    func testFromThisPCToPrivacy() {
        app.buttons["menu_pc"].tap()
        let privacy = app.buttons["pc_privacy"]
        // with very large text the row is only there after scrolling
        for _ in 0..<12 where !(privacy.waitForExistence(timeout: 1) && privacy.isHittable) { app.swipeUp(velocity: .slow) }
        shot("3-this-pc")
        privacy.tap()
        XCTAssert(privacy.waitForNonExistence(timeout: 5), "the page did not open")
        sleep(1)
        shot("4-privacy")
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = "\(language)-\(name)"
        a.lifetime = .keepAlways
        add(a)
    }
}
