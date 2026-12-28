import XCTest

/// The App Store pictures, from the demo (sample data, its bar visible): home, a chat with its sources, the deadlines,
/// this PC, the pairing screen. Not part of CI; `scripts/store-screenshots.sh` runs it for every language and device and
/// saves the pictures. Settings from the environment: STORE_LANG, STORE_CHAT (the demo chat's title in that language).
@MainActor
final class StoreScreenshots: XCTestCase {
    private let app = XCUIApplication()

    func testStoreScreens() throws {
        let env = ProcessInfo.processInfo.environment
        let language = env["STORE_LANG"] ?? "en"
        XCUIDevice.shared.appearance = .dark
        XCUIDevice.shared.orientation = .portrait
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoHour", "9", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        app.launch()
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 20))
        sleep(3)
        shot("1-home")

        // the chat with its answer and sources
        let title = env["STORE_CHAT"] ?? "Electricity bill"
        let chat = app.staticTexts.matching(NSPredicate(format: "label == %@ OR label == %@", title, "\u{200F}" + title)).firstMatch
        for _ in 0..<6 where !chat.exists || !chat.isHittable { app.swipeUp(velocity: .slow) }
        if chat.exists {
            chat.tap()
            sleep(3)
            shot("2-chat")
            // the chat has no back button of its own: start again on the home screen
            app.launch()
            XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 20))
            sleep(2)
        }

        app.go(to: .deadlines)
        sleep(1)
        shot("3-deadlines")
        app.go(to: .pc)
        sleep(1)
        shot("4-this-pc")

        // without a PC, after the first-start pages: pairing, and the demo
        app.launchArguments[1] = "NO"
        app.launchArguments += ["-introSeen", "YES"]
        app.launch()
        sleep(3)
        shot("5-pairing")
    }

    private func shot(_ name: String) {
        let picture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
    }
}
