import XCTest

extension XCUIApplication {
    enum Place: String { case home, deadlines, pc, settings }

    /// the side menu: opened by its button, or beside the screens on a wide window
    @MainActor
    func openMenu(file: StaticString = #filePath, line: UInt = #line) {
        let home = buttons["menu_home"], button = buttons["menu_button"]
        if home.exists && home.isHittable { return }
        // a chat has only the way back (its menu button comes with the next step of the design)
        if !button.waitForExistence(timeout: 5) { navigationBars.buttons.element(boundBy: 0).tap() }
        XCTAssert(button.waitForExistence(timeout: 5), "no menu button", file: file, line: line)
        button.tap()
        XCTAssert(home.waitForExistence(timeout: 5), "the menu did not open", file: file, line: line)
    }

    @MainActor
    func go(to place: Place, file: StaticString = #filePath, line: UInt = #line) {
        openMenu(file: file, line: line)
        let row = buttons["menu_" + place.rawValue]
        for _ in 0..<6 where !row.isHittable { swipeUp() }
        row.tap()
        sleep(1)
    }
}
