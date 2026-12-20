import XCTest

/// Today: one New chat button that asks in the chosen workspace, no question field, and the ways to the deadlines and
/// the last chats. Not part of CI (scheme StarkLLMAudit); runs on a simulator in the demo. TODAY_LANG and TODAY_SIZE
/// take its pictures in another language and text size, TODAY_LANDSCAPE=1 sideways.
@MainActor
final class TodayTests: XCTestCase {
    private let app = XCUIApplication()
    private var env: [String: String] { ProcessInfo.processInfo.environment }
    private var language: String { env["TODAY_LANG"] ?? "en" }

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = env["TODAY_SIZE"] { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        XCUIDevice.shared.orientation = env["TODAY_LANDSCAPE"] == "1" ? .landscapeLeft : .portrait
        addTeardownBlock { await MainActor.run { XCUIDevice.shared.orientation = .portrait } }
        app.launch()
    }

    func testToday() {
        XCTAssert(app.navigationBars.firstMatch.waitForExistence(timeout: 20))
        let beside = app.buttons["menu_new_chat"].waitForExistence(timeout: 2)
        let new = app.buttons["new_chat_button"]
        XCTAssertNotEqual(new.waitForExistence(timeout: 5), beside, "one New chat button, not two and not none")
        XCTAssertEqual(app.textFields.matching(NSPredicate(format: "identifier != 'menu_search'")).count + app.textViews.count, 0,
                       "a question field on Today")
        sleep(2)
        shot("1-today")
        if !beside { XCTAssertGreaterThanOrEqual(new.frame.height, 56) }
        let deadlines = app.buttons["today_deadlines"]
        for _ in 0..<5 where !deadlines.isHittable { app.swipeUp(velocity: .slow) }
        deadlines.tap()
        XCTAssertFalse(deadlines.waitForExistence(timeout: 2), "the heading does not lead to the deadlines")
        app.go(to: .home)
        app.swipeUp()
        sleep(1)
        shot("2-today-end")
        app.questionField().tap()
        shot("3-new-chat")
    }

    private func shot(_ name: String) {
        let picture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        picture.name = "\(language)-\(name)"
        picture.lifetime = .keepAlways
        add(picture)
    }
}
