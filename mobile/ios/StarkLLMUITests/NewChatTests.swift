import XCTest

/// A new chat is one tap away from Today and from an open chat. Not part of CI (scheme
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
        let again = app.buttons["new_chat_in_chat"]
        XCTAssert(again.waitForExistence(timeout: 10), "no new-chat button in the chat")
        let field = app.questionField()
        XCTAssert(field.waitForExistence(timeout: 5), "no question field in the new chat")
        XCTAssertFalse(again.isEnabled, "an empty chat offers another empty one")
        XCTAssert(app.keyboards.firstMatch.waitForExistence(timeout: 5), "the new chat does not open with the keyboard")
        field.tap()
        field.typeText("Which documents do I have?")
        app.buttons["arrow.up"].tapWhenStill(in: app)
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
        XCTAssert(app.navigationBars["Today"].exists || language != "en", "Back did not lead home")
    }

    private func shot(_ name: String) {
        let picture = XCTAttachment(screenshot: app.screenshot())
        picture.name = "\(language)-\(name)"
        picture.lifetime = .keepAlways
        add(picture)
    }

    /// #572: a new chat opens with the PC out of reach; a question that has to wait is shown in it, with the notice, and the
    /// chat stays open. Home lists the question too.
    func testNewChatOffline() {
        app.launchArguments += ["-StarkDemoOffline", "YES"]
        app.launch()
        let new = app.buttons["new_chat_button"]
        XCTAssert(new.waitForExistence(timeout: 10), "no new-chat button on Home")
        expectation(for: NSPredicate(format: "isEnabled == true"), evaluatedWith: new)
        waitForExpectations(timeout: 10)
        new.tap()
        // first the chat, then its field: while it slides in, the button of Today is still there
        XCTAssert(app.buttons["new_chat_in_chat"].waitForExistence(timeout: 10), "the new chat did not open")
        let field = app.questionField()
        field.tap()
        field.typeText("Is my rent paid?")
        app.buttons["arrow.up"].tapWhenStill(in: app)
        // the field is empty once the question waits; the chat is still there and shows it
        XCTAssert(app.buttons["waiting_cancel"].firstMatch.waitForExistence(timeout: 15), "no waiting question in the chat")
        XCTAssert(app.buttons["new_chat_in_chat"].isEnabled && !app.buttons["new_chat_button"].exists, "the chat closed")
        shot("offline-waiting-in-chat")
        app.go(to: .home)
        // the question itself, so that the test holds in every language
        let waiting = app.staticTexts["Is my rent paid?"].firstMatch
        XCTAssert(waiting.waitForExistence(timeout: 5), "the question does not wait visibly on Home")
        shot("offline-waiting-on-home")
    }

}
