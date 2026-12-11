import XCTest

/// The App Store pictures, from the demo (sample data, its bar visible): home, a chat with its sources, the deadlines,
/// this PC, the pairing screen. Not part of CI; `scripts/store-screenshots.sh` runs it for every language and device and
/// saves the pictures. Settings from the environment: STORE_LANG, STORE_CHAT (the demo chat's title in that language),
/// STORE_TABS (the tabs' names in that language, separated by "|": on the iPad the tabs are buttons at the top).
@MainActor
final class StoreScreenshots: XCTestCase {
    private let app = XCUIApplication()
    private var tabNames: [String] = []

    /// a tab: in the iPhone's tab bar, or the iPad's button of that name
    private func tab(_ i: Int) -> XCUIElement {
        let bar = app.tabBars.buttons.element(boundBy: i)
        if bar.exists || i >= tabNames.count { return bar }
        return app.descendants(matching: .any).matching(NSPredicate(format: "label == %@ OR label == %@", tabNames[i], "\u{200F}" + tabNames[i])).firstMatch
    }

    func testStoreScreens() throws {
        let env = ProcessInfo.processInfo.environment
        let language = env["STORE_LANG"] ?? "en"
        tabNames = (env["STORE_TABS"] ?? "").split(separator: "|").map(String.init)
        XCUIDevice.shared.appearance = .dark
        XCUIDevice.shared.orientation = .portrait
        app.launchArguments = ["-StarkDemo", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        app.launch()
        XCTAssert(tab(0).waitForExistence(timeout: 20))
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
            XCTAssert(tab(0).waitForExistence(timeout: 20))
            sleep(2)
        }

        tab(1).tap()
        sleep(2)
        shot("3-deadlines")
        tab(2).tap()
        sleep(2)
        shot("4-this-pc")

        // the first screen without a PC: pairing, and the demo
        app.launchArguments[1] = "NO"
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
