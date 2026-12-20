import XCTest

/// The pages of the first start and "Help & guide", without a PC. MENU_LANG and MENU_SIZE as in SideMenuTests. Not part of CI.
@MainActor
final class FirstStartTests: XCTestCase {
    private let app = XCUIApplication()
    private var language: String { ProcessInfo.processInfo.environment["MENU_LANG"] ?? "en" }

    func testFirstStartAndHelp() {
        continueAfterFailure = false
        // no launch argument for introSeen: it would cover what the app itself stores
        app.launchArguments = ["-StarkDemo", "NO", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = ProcessInfo.processInfo.environment["MENU_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        app.launch()
        let next = app.buttons["intro_next"]
        XCTAssert(next.waitForExistence(timeout: 15), "no first-start pages (introSeen must not be stored)")
        shot("1-first")
        next.tap(); sleep(1); shot("2-second")
        next.tap(); sleep(1); shot("3-third")
        XCTAssertFalse(app.buttons["intro_skip"].exists, "Skip on the last page")
        // the help is there before a PC is paired, and the way back leads to the same page
        app.go(to: .help)
        shot("4-help")
        XCTAssertFalse(app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'help_'")).firstMatch.exists, "a text is shown as its key")
        let topic = app.buttons.matching(identifier: "help_trouble").firstMatch
        for _ in 0..<14 where !(topic.exists && topic.isHittable) { app.swipeUp(velocity: .slow) }
        topic.tap(); sleep(1); shot("5-help-trouble")
        app.swipeUp(); shot("6-help-end")
        app.go(to: .home)
        XCTAssert(next.waitForExistence(timeout: 5))
        next.tap()
        XCTAssertFalse(next.waitForExistence(timeout: 2))
        shot("7-pair")
        // read once is enough
        app.launch()
        sleep(3)
        XCTAssertFalse(next.exists, "the first-start pages come again")
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: app.screenshot())
        a.name = "\(language)-\(name)"
        a.lifetime = .keepAlways
        add(a)
    }
}
