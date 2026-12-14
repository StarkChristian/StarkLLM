import XCTest

/// A new chat is one tap away from Home, from a workspace and from an open chat. Not part of CI (scheme
/// StarkLLMAudit); runs on a simulator in the demo. NEWCHAT_LANG takes pictures in another language (fa: right to left).
@MainActor
final class NewChatTests: XCTestCase {
    private let app = XCUIApplication()
    private var language: String { ProcessInfo.processInfo.environment["NEWCHAT_LANG"] ?? "en" }

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
    }

    func testNewChatInOneTap() {
        app.launch()
        let new = app.buttons["new_chat_button"]
        XCTAssert(new.waitForExistence(timeout: 10), "no new-chat button on Home")
        // it waits for the PC's workspace
        expectation(for: NSPredicate(format: "isEnabled == true"), evaluatedWith: new)
        waitForExpectations(timeout: 10)
        shot("1-home")
        new.tap()
        // an empty chat: its own new-chat button waits until something was asked
        let field = app.textViews.firstMatch.exists ? app.textViews.firstMatch : app.textFields.firstMatch
        XCTAssert(field.waitForExistence(timeout: 5), "no question field in the new chat")
        let again = app.buttons["new_chat_in_chat"]
        XCTAssert(again.waitForExistence(timeout: 5), "no new-chat button in the chat")
        XCTAssertFalse(again.isEnabled, "an empty chat offers another empty one")
        field.tap()
        field.typeText("Which documents do I have?")
        app.buttons["arrow.up"].tap()
        XCTAssert(app.buttons.matching(NSPredicate(format: "label ==[c] 'Copy' OR identifier == 'doc.on.doc'")).firstMatch
            .waitForExistence(timeout: 20) || language != "en", "no answer")
        shot("2-chat")
        XCTAssert(again.isEnabled, "no new chat from a chat with an answer")
        again.tap()
        XCTAssertFalse(app.staticTexts["Which documents do I have?"].waitForExistence(timeout: 2), "still the old chat")
        shot("3-new-chat")
        // Back leads home, not to the old chat
        app.navigationBars.buttons.element(boundBy: 0).tap()
        XCTAssert(new.waitForExistence(timeout: 5))
        XCTAssert(app.staticTexts.matching(NSPredicate(format: "label == 'Home' OR identifier == 'nav_home'")).firstMatch.exists
                  || language != "en", "Back did not lead home")
    }

    private func shot(_ name: String) {
        let picture = XCTAttachment(screenshot: app.screenshot())
        picture.name = "\(language)-\(name)"
        picture.lifetime = .keepAlways
        add(picture)
    }
}
