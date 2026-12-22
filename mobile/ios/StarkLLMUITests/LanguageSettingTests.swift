import XCTest

/// Settings > Language opens the iPhone's settings, where the app's page offers the language. MENU_LANG as in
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
        sleep(3)
        // the Simulator (27.3) stays on the page where the settings were last; the way to the app's page is to be seen on an iPhone
        shot("iphone-settings", of: settings)
        settings.terminate()
    }

    /// MENU_SIZE as in SideMenuTests: the heading of the new documents and the names of the calendars are whole
    func testWholeNames() {
        let environment = ProcessInfo.processInfo.environment
        let language = environment["MENU_LANG"] ?? "en"
        app.launchArguments = ["-StarkDemo", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = environment["MENU_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        app.launch()
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 15))
        for i in 0..<5 { app.swipeUp(velocity: .slow); shot("today-\(i)") }
        app.go(to: .settings)
        for i in 0..<4 { app.swipeUp(velocity: .slow); shot("settings-\(i)") }
        app.swipeDown(); app.swipeDown()
        let calendar = app.buttons["settings_calendar"]
        for _ in 0..<6 where !calendar.isHittable { app.swipeUp(velocity: .slow) }
        calendar.tap()
        sleep(1)
        for i in 0..<3 { app.swipeUp(velocity: .slow); shot("calendars-\(i)") }
    }

    private func shot(_ name: String, of shown: XCUIApplication? = nil) {
        let picture = XCTAttachment(screenshot: (shown ?? app).screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
    }
}
