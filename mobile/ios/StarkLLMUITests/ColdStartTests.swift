import XCTest

/// The app starts while the PC cannot be reached (#668), in the demo: Home and Deadlines show what was kept, and a new
/// chat takes a question for later. COLD_LANG takes the pictures in another language. Not part of CI.
@MainActor
final class ColdStartTests: XCTestCase {
    func testStartWithoutThePC() {
        continueAfterFailure = false
        let language = ProcessInfo.processInfo.environment["COLD_LANG"] ?? "en"
        let app = XCUIApplication()
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoColdStart", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        app.launch()
        let new = app.buttons["new_chat_button"]
        XCTAssert(new.waitForExistence(timeout: 10))
        XCTAssert(new.isEnabled, "no new chat without the PC")
        sleep(4)
        shot(app, "\(language)-cold-home")
        if language == "en" {
            XCTAssert(app.staticTexts["Saved on this device. May be out of date."].exists, "kept deadlines are not marked")
            XCTAssert(app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'Not connected'")).firstMatch.exists)
        }
        app.go(to: .deadlines)
        sleep(3)
        shot(app, "\(language)-cold-deadlines")
        app.go(to: .home)
        new.tap()
        XCTAssert(app.buttons["new_chat_in_chat"].waitForExistence(timeout: 5), "the new chat did not open")
        let field = app.textViews.firstMatch.exists ? app.textViews.firstMatch : app.textFields.firstMatch
        field.tap()
        field.typeText("Is my rent paid?")
        app.buttons["arrow.up"].tapWhenStill(in: app)
        XCTAssert(new.waitForExistence(timeout: 15), "not back on Home")
        XCTAssert(app.staticTexts["Is my rent paid?"].waitForExistence(timeout: 5), "the question does not wait on Home")
        shot(app, "\(language)-cold-waiting")
    }

    private func shot(_ app: XCUIApplication, _ name: String) {
        let picture = XCTAttachment(screenshot: app.screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
    }
}
