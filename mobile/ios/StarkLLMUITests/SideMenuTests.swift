import XCTest

/// The side menu in the demo (chat page F, step I1): every place and a chat is reached through it. MENU_LANG takes the
/// pictures in another language (fa: the menu comes from the right). Not part of CI.
@MainActor
final class SideMenuTests: XCTestCase {
    private let app = XCUIApplication()
    private var language: String { ProcessInfo.processInfo.environment["MENU_LANG"] ?? "en" }
    private var menuShown: Bool { app.buttons["menu_home"].exists && app.buttons["menu_home"].isHittable }

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoLevel", "manage", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        // MENU_SIZE: a UIContentSizeCategory name
        if let size = ProcessInfo.processInfo.environment["MENU_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        XCUIDevice.shared.orientation = .portrait
        app.launch()
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 15))
    }

    override func tearDown() { XCUIDevice.shared.orientation = .portrait }

    func testPlaces() {
        sleep(2)
        shot("1-home")
        app.openMenu()
        XCTAssert(app.buttons["menu_home"].isSelected)
        shot("2-menu")
        let side = app.buttons["menu_home"].frame.midX < app.frame.midX
        XCTAssertEqual(side, !["ar", "fa"].contains(language), "the menu is on the wrong side")
        app.go(to: .documents)
        XCTAssert(app.descendants(matching: .any)["document"].firstMatch.waitForExistence(timeout: 5), "no documents")
        shot("3-documents")
        app.go(to: .deadlines)
        shot("3-deadlines")
        app.openMenu()
        XCTAssert(app.buttons["menu_deadlines"].isSelected)
        app.go(to: .pc)
        app.go(to: .privacy)
        shot("5-privacy")
        // with the largest text it is further down
        let offline = app.buttons["privacy_offline"]
        for i in 0..<8 where !(offline.exists && offline.isHittable) { app.swipeUp(velocity: .slow); shot("5-privacy-\(i)") }
        XCTAssert(offline.exists, "the switch is missing")
        app.swipeUp()
        shot("6-privacy-end")
        app.go(to: .settings)
        shot("4-settings")
        app.go(to: .home)
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 5))
        // an iPad sideways: the menu stands beside Home and has no button; a phone is too low for that
        let beside = UIDevice.current.userInterfaceIdiom == .pad
        XCUIDevice.shared.orientation = .landscapeLeft
        sleep(2)
        XCTAssertEqual(menuShown, beside)
        XCTAssertNotEqual(app.buttons["menu_button"].exists, beside)
        shot("7-home-landscape")
    }

    /// the heading on Today leads to all documents; a workspace there starts a chat in it
    func testDocuments() {
        let all = app.buttons["today_documents"]
        // clear of the New chat bar, which lies over the end of the list
        for _ in 0..<14 where !(all.exists && all.isHittable && all.frame.maxY < app.frame.height * 0.7) { app.swipeUp(velocity: .slow) }
        shot("11-home-documents")
        all.tap()
        let workspace = app.buttons.matching(identifier: "workspace")
        XCTAssert(app.descendants(matching: .any)["document"].firstMatch.waitForExistence(timeout: 5), "no documents")
        for i in 0..<14 where !(workspace.firstMatch.exists && workspace.firstMatch.isHittable) { shot("12-documents-\(i)"); app.swipeUp(velocity: .slow) }
        app.swipeUp()
        shot("13-documents-end")
        let last = workspace.element(boundBy: workspace.count - 1), name = last.label, first = workspace.firstMatch.label
        last.tap()
        XCTAssert(app.buttons["new_chat_in_chat"].waitForExistence(timeout: 5), "no chat")
        shot("14-chat")
        app.openMenu()
        let chosen = app.descendants(matching: .any)["menu_workspace"].firstMatch
        XCTAssert(chosen.waitForExistence(timeout: 5))
        XCTAssertEqual(chosen.value as? String, name, "the menu is in another workspace")
        // the app remembers the choice: back to the first one, which has the sample chat other tests open
        chosen.tap()
        app.buttons[first].firstMatch.tap()
        XCTAssert(app.buttons.matching(identifier: "menu_chat").firstMatch.waitForExistence(timeout: 5), "the first workspace has no chat")
    }

    func testChatsOfTheMenu() {
        app.openMenu()
        let chat = app.buttons.matching(identifier: "menu_chat").firstMatch
        XCTAssert(chat.waitForExistence(timeout: 10), "no chats in the menu")
        let search = app.textFields["menu_search"]
        search.tap()
        search.typeText("zzz")
        XCTAssert(chat.waitForNonExistence(timeout: 3), "the search keeps chats without the text")
        XCTAssert(app.staticTexts["No chat with this title in this workspace."].exists || language != "en", "the empty result does not name the workspace")
        search.typeText(String(repeating: XCUIKeyboardKey.delete.rawValue, count: 3))
        XCTAssert(chat.waitForExistence(timeout: 3))
        chat.tap()
        XCTAssert(app.buttons["new_chat_in_chat"].waitForExistence(timeout: 5), "the chat did not open")
        shot("5-chat")
        app.openMenu()
        app.buttons["menu_new_chat"].tap()
        let again = app.buttons["new_chat_in_chat"]
        XCTAssert(again.waitForExistence(timeout: 5), "no new chat from the menu")
        expectation(for: NSPredicate(format: "isEnabled == false"), evaluatedWith: again)
        waitForExpectations(timeout: 5)
    }

    /// step I3: a chat has the way back, the menu button, and the switch of the knowledge base in sight
    func testMenuAndSwitchInAChat() {
        app.buttons["new_chat_button"].tap()
        XCTAssert(app.buttons["new_chat_in_chat"].waitForExistence(timeout: 5))
        let knowledge = app.descendants(matching: .any)["switch_kb"].firstMatch
        XCTAssert(knowledge.waitForExistence(timeout: 5), "no switch at the question field")
        XCTAssertFalse(app.descendants(matching: .any)["switch_web"].exists, "a web switch for a PC that does not offer it")
        let before = knowledge.value as? String
        knowledge.tap()
        sleep(1)
        XCTAssertNotEqual(knowledge.value as? String, before, "the switch does not turn")
        shot("8-chat-switch")
        knowledge.tap()
        sleep(1)
        XCTAssertEqual(knowledge.value as? String, before)
        let bar = app.navigationBars.firstMatch
        XCTAssert(bar.buttons["menu_button"].isHittable, "no menu button in the chat")
        let back = bar.buttons.element(boundBy: 0)
        XCTAssertNotEqual(back.identifier, "menu_button", "the way back is gone")
        bar.buttons["menu_button"].tap()
        XCTAssert(app.buttons["menu_home"].waitForExistence(timeout: 5), "the menu did not open over the chat")
        XCTAssert(app.keyboards.firstMatch.waitForNonExistence(timeout: 3), "the keyboard lies over the menu")
        shot("9-menu-over-chat")
        app.buttons["menu_close"].coordinate(withNormalizedOffset: CGVector(dx: ["ar", "fa"].contains(language) ? 0.03 : 0.97, dy: 0.6)).tap()
        XCTAssert(app.buttons["menu_home"].waitForNonExistence(timeout: 3))
        back.tap()
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 5), "Back did not lead to Today")
    }

    /// a later PC, which says that it searches the web for a phone
    func testWebSwitch() {
        app.terminate()
        app.launchArguments += ["-StarkDemoWebSearch", "YES"]
        app.launch()
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 15))
        _ = app.questionField()
        let web = app.descendants(matching: .any)["switch_web"].firstMatch
        XCTAssert(web.waitForExistence(timeout: 5), "no web switch")
        web.tap()
        sleep(1)
        shot("10-web-switch")
        web.tap()
    }

    /// closed by a tap beside it and by a swipe; opened by a swipe from the edge of Home
    func testGestures() throws {
        app.openMenu()
        try XCTSkipUnless(app.buttons["menu_button"].exists || app.buttons["menu_close"].exists, "the menu stands beside the screens here")
        let rtl = ["ar", "fa"].contains(language)
        let at = { (x: Double) in self.app.coordinate(withNormalizedOffset: CGVector(dx: rtl ? 1 - x : x, dy: 0.6)) }
        at(0.97).tap()
        XCTAssert(app.buttons["menu_home"].waitForNonExistence(timeout: 3), "a tap beside the menu does not close it")
        at(0.01).press(forDuration: 0.05, thenDragTo: at(0.7))
        XCTAssert(app.buttons["menu_home"].waitForExistence(timeout: 3), "a swipe from the edge does not open the menu")
        at(0.6).press(forDuration: 0.05, thenDragTo: at(0.05))
        XCTAssert(app.buttons["menu_home"].waitForNonExistence(timeout: 3), "a swipe does not close the menu")
    }

    /// turned to landscape and back: the same chat and the text in its field are still there
    func testTurning() {
        app.buttons["new_chat_button"].tap()
        XCTAssert(app.buttons["new_chat_in_chat"].waitForExistence(timeout: 5))
        let field = app.questionField()
        field.tap()
        field.typeText("Is my rent paid?")
        for (name, turn) in [("landscape", UIDeviceOrientation.landscapeLeft), ("portrait", .portrait)] {
            XCUIDevice.shared.orientation = turn
            sleep(2)
            shot("6-\(name)")
            XCTAssert(app.buttons["new_chat_in_chat"].exists, "the chat is gone after turning to \(name)")
            XCTAssert(app.descendants(matching: .any).matching(NSPredicate(format: "value == 'Is my rent paid?'")).firstMatch.exists,
                      "the text is gone after turning to \(name)")
        }
    }

    private func shot(_ name: String) {
        let picture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())   // of the app alone, landscape is cut off
        picture.name = "\(language)-\(name)"
        picture.lifetime = .keepAlways
        add(picture)
    }
}
