import XCTest

/// Home: a question asked before the PC's workspaces are loaded is not lost; it goes out once they are, and the
/// screen says so meanwhile. Not part of CI (scheme StarkLLMAudit); runs on a simulator in the demo.
@MainActor
final class HomeAskTests: XCTestCase {
    private let app = XCUIApplication()

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoSlowWorkspaces", "20", "-AppleLanguages", "(en)",
                               "-AppleLocale", "en"]
    }

    func testQuestionWaitsForTheWorkspace() {
        app.launch()
        let field = app.textViews.firstMatch.exists ? app.textViews.firstMatch : app.textFields.firstMatch
        XCTAssert(field.waitForExistence(timeout: 10))
        field.tap()
        field.typeText("Which documents do I have?")
        app.buttons["arrow.up"].tapWhenStill(in: app)
        XCTAssert(app.staticTexts["Your question goes out as soon as your PC's documents have loaded."].waitForExistence(timeout: 3),
                  "no word that the question waits")
        // the chat opens with the question once the workspaces are there
        let asked = app.staticTexts["Which documents do I have?"]
        XCTAssert(asked.waitForExistence(timeout: 30), "the waiting question did not go out")
        XCTAssert(app.buttons.matching(NSPredicate(format: "label ==[c] 'Copy'")).firstMatch.waitForExistence(timeout: 20),
                  "no answer")
    }
}
