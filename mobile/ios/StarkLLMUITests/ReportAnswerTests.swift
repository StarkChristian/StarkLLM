import XCTest

/// "Report this answer" in the demo, as App Review sees it: report, write to StarkLLM, take back. MENU_LANG and MENU_SIZE as
/// in SideMenuTests. Not part of CI.
@MainActor
final class ReportAnswerTests: XCTestCase {
    private let app = XCUIApplication()
    private var language: String { ProcessInfo.processInfo.environment["MENU_LANG"] ?? "en" }

    func testReportWriteAndTakeBack() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-ask.workspace.demo", "1", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = ProcessInfo.processInfo.environment["MENU_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        app.launch()
        app.openMenu()
        let chat = app.buttons.matching(identifier: "menu_chat").firstMatch
        XCTAssert(chat.waitForExistence(timeout: 15), "no chat in the menu")
        chat.tap()
        let report = app.buttons["report"]
        XCTAssert(report.waitForExistence(timeout: 10), "no Report under the answer")
        let before = report.label
        reach(report).tap()

        let send = app.buttons["report_send"]
        XCTAssert(send.waitForExistence(timeout: 5), "no sheet")
        XCTAssertFalse(send.isEnabled, "Report without a reason")
        sleep(1)
        shot("1-choose")
        let wrong = app.buttons["report_wrong"]
        reach(wrong).tap()
        // with the largest text the last reason can be below the screen, where a list has no row yet
        let other = app.buttons["report_other"]
        XCTAssert(wrong.isSelected && !(other.exists && other.isSelected), "VoiceOver is not told which reason is chosen")
        XCTAssert(send.isEnabled)
        let note = app.descendants(matching: .any)["report_note"].firstMatch
        reach(note).tap()
        note.typeText("It was 25")
        XCTAssert(reach(app.staticTexts["report_where"]).exists, "it does not say where the report stays")
        shot("2-note")
        send.tap()

        XCTAssert(app.descendants(matching: .any)["report_marked"].firstMatch.waitForExistence(timeout: 5), "not kept")
        let question = app.switches["report_send_question"].firstMatch
        XCTAssertEqual(reach(question).value as? String, "0", "the question is included without being asked")
        sleep(1)
        shot("3-done")
        // the Simulator has no mail account
        let write = reach(app.buttons["report_write"])
        XCTAssertFalse(app.staticTexts["report_where"].exists, "\"nothing is sent\" beside the email")
        XCTAssert(reach(app.staticTexts["report_write_hint"]).exists, "it does not say what the email holds")
        for _ in 0..<4 where !write.exists || !write.isHittable { app.swipeDown(velocity: .slow) }
        write.tap()
        let copy = app.buttons["report_copy_address"]
        XCTAssert(reach(copy).exists, "no address to copy")
        XCTAssert(app.staticTexts["report_address"].exists)
        shot("4-no-mail")
        copy.tap()
        app.buttons["report_close"].tap()

        XCTAssert(report.waitForExistence(timeout: 5))
        XCTAssertNotEqual(report.label, before, "the answer does not say that it is reported")
        XCTAssertEqual(app.descendants(matching: .any)["answer"].firstMatch.value as? String, report.label)
        sleep(1)
        shot("5-reported")
        reach(report).tap()
        let undo = app.buttons["report_undo"]
        XCTAssert(send.waitForExistence(timeout: 5) && send.isEnabled, "the report is not shown again")
        reach(undo).tap()
        XCTAssert(send.waitForNonExistence(timeout: 5))
        XCTAssertEqual(report.label, before, "not taken back")
        shot("6-taken-back")
    }

    func testTheContactLineInSettings() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if let size = ProcessInfo.processInfo.environment["MENU_SIZE"], !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        app.launch()
        app.openMenu()
        app.go(to: .settings)
        let line = app.descendants(matching: .any)["contact_text"].firstMatch
        for _ in 0..<20 where !line.exists || !line.isHittable { app.swipeUp(velocity: .slow) }
        XCTAssert(line.exists, "no contact in Settings")
        app.swipeUp()
        sleep(1)
        shot("7-settings")
        let link = app.links.firstMatch
        XCTAssert(link.waitForExistence(timeout: 3), "the address is not a link")
        // in Arabic and Persian the address starts the second line, and the frame of the link is that of both lines
        if ["ar", "fa"].contains(language) { link.coordinate(withNormalizedOffset: CGVector(dx: 0.85, dy: 0.75)).tap() } else { link.tap() }
        XCTAssert(app.buttons["report_copy_address"].waitForExistence(timeout: 5), "no address to copy")
        sleep(1)
        XCTAssert(app.buttons["report_copy_address"].isHittable, "the address is out of sight")
        shot("8-settings-no-mail")
    }

    /// scrolls until the element can be tapped
    @discardableResult
    private func reach(_ element: XCUIElement) -> XCUIElement {
        for _ in 0..<12 where !element.exists || !element.isHittable { app.swipeUp(velocity: .slow) }
        return element
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = "\(language)-\(name)"
        a.lifetime = .keepAlways
        add(a)
    }
}
