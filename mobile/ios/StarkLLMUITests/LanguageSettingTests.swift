import XCTest

/// Settings > Language leads to the app's page in the iPhone's settings, where the language is chosen. MENU_LANG as in
/// SideMenuTests. Not part of CI.
@MainActor
final class LanguageSettingTests: XCTestCase {
    private let app = XCUIApplication()

    func testLanguageRow() {
        let language = ProcessInfo.processInfo.environment["MENU_LANG"] ?? "en"
        app.launchArguments = ["-StarkDemo", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        app.launch()
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 15))
        app.go(to: .settings)
        let row = app.buttons["settings_language"]
        XCTAssert(row.waitForExistence(timeout: 5))
        shot("settings")
        row.tap()
        let settings = XCUIApplication(bundleIdentifier: "com.apple.Preferences")
        XCTAssert(settings.wait(for: .runningForeground, timeout: 10), "the iPhone's settings did not open")
        sleep(2)
        shot("iphone-settings", of: settings)
        settings.terminate()
    }

    private func shot(_ name: String, of shown: XCUIApplication? = nil) {
        let picture = XCTAttachment(screenshot: (shown ?? app).screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
    }
}
