import XCTest

/// The scenarios of docs/mobile-scenarios.md that run on their own, in the demo (simulator) or against a paired PC
/// (SCEN_REAL=1, a real device). Not part of CI (scheme StarkLLMAudit). Each test is named after its scenario.
@MainActor
final class ScenarioTests: XCTestCase {
    private let app = XCUIApplication()
    private let env = ProcessInfo.processInfo.environment
    private var real: Bool { env["SCEN_REAL"] == "1" }

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = real ? ["-StarkDemo", "NO"] : ["-StarkDemo", "YES"]
        app.launchArguments += ["-AppleLanguages", "(en)", "-AppleLocale", "en"]
    }

    /// M04: the answer comes with its sources, and a follow-up in the same chat is answered too
    func testM04AskAndFollowUp() {
        app.launch()
        ask(env["SCEN_QUESTION"] ?? "How much do I have to pay?")
        XCTAssert(copies(1), "no answer")
        let sources = app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] '.pdf' OR label CONTAINS[c] '.txt' OR label CONTAINS[c] '.png' OR label CONTAINS[c] '.jpg'"))
        note("sources: \(sources.count)")
        XCTAssert(sources.count > 0, "the answer names no source")
        shot("M04-1-answer")
        // the demo's chat holds one fixed question and answer: a follow-up is checked against a real PC only
        guard real else { return }
        ask("Why?")
        XCTAssert(copies(2), "no answer to the follow-up")
        shot("M04-2-follow-up")
    }

    /// M10: Stop ends the answer within 2 s
    func testM10Stop() {
        app.launch()
        ask(env["SCEN_LONG"] ?? "Explain every letter I have in detail, one paragraph each.")
        let stop = app.buttons["stop.fill"]
        XCTAssert(stop.waitForExistence(timeout: 30), "no Stop button while answering")
        sleep(real ? 3 : 1)
        stop.tap()
        let start = Date()
        let gone = NSPredicate(format: "exists == false")
        expectation(for: gone, evaluatedWith: stop)
        waitForExpectations(timeout: 4)
        let took = Date().timeIntervalSince(start)
        note("stopped after \(String(format: "%.1f", took)) s")
        shot("M10-stopped")
        XCTAssert(took <= 2.5, "Stop took \(took) s")
    }

    /// M10, the PC has not given its first sign yet: the app says that Stop was noted, and the answer ends afterwards
    func testM10StopIsNoted() throws {
        try XCTSkipIf(real, "the demo's PC answers late on purpose")
        app.launchArguments += ["-StarkDemoSlowAnswer", "12"]
        app.launch()
        ask("Explain every letter I have in detail, one paragraph each.")
        let stop = app.buttons["stop.fill"]
        XCTAssert(stop.waitForExistence(timeout: 10), "no Stop button while answering")
        XCTAssertFalse(app.staticTexts["Stopping…"].exists)
        stop.tap()
        XCTAssert(app.staticTexts["Stopping…"].waitForExistence(timeout: 2), "nothing says that Stop was noted")
        shot("M10-stopping")
        XCTAssert(stop.waitForNonExistence(timeout: 15), "the answer did not end")
        XCTAssertFalse(app.staticTexts["Stopping…"].exists)
    }

    /// M11: a chat deleted from the workspace's list is gone after the confirmation
    func testM11DeleteChat() {
        app.launch()
        // there is at least one chat to delete
        ask("A chat to delete")
        XCTAssert(copies(1), "no answer")
        sleep(2)
        // a real PC holds the user's own chats: only the chat made here may be deleted, found by its title
        let title = app.navigationBars.firstMatch.identifier
        XCTAssertFalse(title.isEmpty || title == "New chat", "the new chat has no title to find it by")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        let workspace = app.buttons.matching(NSPredicate(format: "label == 'Workspaces'")).firstMatch
        XCTAssert(workspace.waitForExistence(timeout: 5))
        // the workspace's chat list: the list at the end of Home
        let link = app.buttons.matching(NSPredicate(format: "label == %@", env["SCEN_WORKSPACE"] ?? "Letters")).firstMatch
        // above the ask bar, which lies over the end of the list (on the iPad a tap there hit its Add button)
        let bar = app.buttons["Add"].firstMatch
        for _ in 0..<10 where !link.exists || !link.isHittable || (bar.exists && link.frame.maxY > bar.frame.minY - 60) {
            app.swipeUp()
        }
        link.tap()
        // the chats: the rows with a button (the first row is the "Chats" heading)
        let rows = app.cells.containing(.button, identifier: nil)
        XCTAssert(rows.firstMatch.waitForExistence(timeout: 10), "no chats in the workspace")
        sleep(2)
        // a long list shows only some of its rows: the deleted chat's title is counted, not the rows
        let mine = NSPredicate(format: "label == %@", title)
        let same = app.buttons.matching(mine)
        let first = app.cells.containing(mine).firstMatch
        XCTAssert(first.waitForExistence(timeout: 5), "the chat made here is not in the list")
        let before = same.count
        first.swipeLeft()
        app.buttons.matching(NSPredicate(format: "label == 'Delete chat' OR label == 'Delete'")).firstMatch.tap()
        let confirm = app.alerts.buttons["Delete"]
        XCTAssert(confirm.waitForExistence(timeout: 5), "no confirmation")
        shot("M11-confirm")
        confirm.tap()
        sleep(3)
        note("chats titled '\(title)': \(before) -> \(same.count)")
        shot("M11-deleted")
        XCTAssertLessThan(same.count, before, "the chat is still listed")
    }

    /// #672: Recent shows chats of workspaces beyond the PC's first eight. Reads only; prints numbers, no titles.
    func testRecentOfNewerWorkspaces() throws {
        try XCTSkipUnless(real, "the demo has two workspaces")
        app.launch()
        let menu = app.buttons.matching(NSPredicate(format: "label == 'Workspaces'")).firstMatch
        XCTAssert(menu.waitForExistence(timeout: 40), "the PC's workspaces did not come")
        sleep(8)
        menu.tap()
        sleep(1)
        let names = app.collectionViews.buttons.allElementsBoundByIndex.map(\.label)
        app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.1)).tap()
        var seen: Set<Int> = []
        for _ in 0..<4 {
            for label in app.cells.buttons.allElementsBoundByIndex.map(\.label) {
                if let i = names.lastIndex(where: { label.hasSuffix(", " + $0) }) { seen.insert(i + 1) }
            }
            app.swipeUp()
        }
        note("workspaces: \(names.count), Recent shows chats of number: \(seen.sorted())")
        try XCTSkipIf(names.count <= 8, "the PC has \(names.count) workspaces: the old limit did not matter")
        XCTAssert(seen.contains { $0 > 8 }, "no chat of a workspace beyond the first eight")
    }

    /// M06, M07, M17 on a device, after SafariShareTests.testSendPDFToThePC: a question about the test letter is answered
    /// from it, names it as a source and warns. The letter is a scam, so its date must not be among the deadlines (the PC
    /// leaves those out: deadlines_service.py); SCEN_LETTER_REAL=1 for a genuine one, whose date must be. SCEN_LETTER is its file name without
    /// the ending, SCEN_LETTER_ASK the question, SCEN_LETTER_SAYS a text of the letter, SCEN_LETTER_SENDER its sender.
    func testLetterSentBefore() throws {
        try XCTSkipUnless(real, "needs the letter on a real PC")
        let letter = try XCTUnwrap(env["SCEN_LETTER"], "SCEN_LETTER is not set")
        let workspace = try XCTUnwrap(env["SCEN_WORKSPACE"], "SCEN_WORKSPACE is not set")
        continueAfterFailure = true
        app.launch()
        let menu = app.buttons.matching(NSPredicate(format: "label == 'Workspaces'")).firstMatch
        XCTAssert(menu.waitForExistence(timeout: 40), "the PC's workspaces did not come")
        let before = menu.value as? String ?? ""
        choose(workspace, in: menu)
        guard menu.value as? String == workspace else { return XCTFail("the workspace was not chosen") }
        ask(env["SCEN_LETTER_ASK"] ?? "Should I pay this letter?")
        XCTAssert(copies(1), "no answer")
        sleep(2)
        let has = { (text: String) in self.app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS[c] %@", text)).firstMatch.exists }
        note("M06 source named: \(has(letter)), letter's text in the answer: \(has(env["SCEN_LETTER_SAYS"] ?? "89,50"))")
        note("M17 warning words: \(["scam", "fraud", "Betrug", "gift card", "Gutschein", "Warn", "Vorsicht"].filter(has))")
        shot("M17-answer-end")
        app.swipeDown()
        shot("M17-answer-start")
        app.navigationBars.buttons.element(boundBy: 0).tap()
        if menu.waitForExistence(timeout: 5), before != workspace { choose(before, in: menu) }
        tab(1)
        sleep(4)
        let sender = env["SCEN_LETTER_SENDER"] ?? "Muster"
        for _ in 0..<12 where !has(sender) { app.swipeUp() }
        note("M07 in Deadlines: \(has(sender))")
        let genuine = env["SCEN_LETTER_REAL"] == "1"
        XCTAssertEqual(has(sender), genuine, genuine ? "the letter's date is not among the deadlines" : "a scam's date is among the deadlines")
        shot("M07-deadlines")
    }

    private func choose(_ workspace: String, in menu: XCUIElement) {
        guard menu.value as? String != workspace else { return }
        menu.tap()
        let row = app.collectionViews.buttons.matching(NSPredicate(format: "label == %@", workspace)).firstMatch
        if row.waitForExistence(timeout: 3) { row.tap() } else { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.1)).tap() }
        sleep(1)
    }

    /// #645 on a device: after a start and after a return from the background the line under the PC's name ends at
    /// "Connected" only once the PC answered. Also notes the StarkLLM version of the PC that answers.
    func testConnectionAfterBackground() throws {
        try XCTSkipUnless(real, "a real PC only")
        app.launch()
        XCTAssert(lines(for: 30).last == "Connected", "not connected after the start")
        XCUIDevice.shared.press(.home)
        sleep(20)
        app.activate()
        XCTAssert(lines(for: 30).last == "Connected", "not connected after the return")
        tab(2)
        let version = app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS 'on the PC'")).firstMatch
        if version.waitForExistence(timeout: 10) {
            note("PC: \(version.label.replacingOccurrences(of: "\n", with: " "))")
        }
    }

    /// what the line under the PC's name says, in order, until it says "Connected"
    private func lines(for seconds: TimeInterval) -> [String] {
        let words = ["Connecting…", "Not connected", "Connected"]
        let row = app.descendants(matching: .any).matching(NSPredicate(format: "label ENDSWITH 'onnecting…' OR label ENDSWITH 'onnected'")).firstMatch
        var seen: [String] = []
        let start = Date()
        while Date().timeIntervalSince(start) < seconds {
            if row.exists, let word = words.first(where: { row.label.hasSuffix($0) }), seen.last != word {
                seen.append(word)
                note("\(String(format: "%.1f", Date().timeIntervalSince(start))) s: \(word)")
            }
            if seen.last == "Connected" { break }
            usleep(150_000)
        }
        return seen
    }

    private func tab(_ index: Int) {
        let bar = app.tabBars.buttons
        if bar.count > index { bar.element(boundBy: index).tap() }
    }

    /// M08 (demo only): the PC cannot be reached; the question waits visibly and is not lost
    func testM08OfflineQueue() throws {
        try XCTSkipIf(real, "on a device this needs Wi-Fi and data off: run by hand")
        app.launchArguments += ["-StarkDemoOffline", "YES"]
        app.launch()
        ask("Is my rent paid?")
        let waiting = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'Waiting' OR label CONTAINS[c] 'stays on this device'")).firstMatch
        XCTAssert(waiting.waitForExistence(timeout: 15), "the question does not wait visibly")
        shot("M08-waiting")
        // the demo keeps its waiting questions in memory only, so a restart is checked on a device
    }

    // MARK: helpers

    private func ask(_ text: String) {
        let field = app.textViews.firstMatch.exists ? app.textViews.firstMatch : app.textFields.firstMatch
        XCTAssert(field.waitForExistence(timeout: 20), "no question field")
        field.tap()
        field.typeText(text)
        let send = app.buttons["arrow.up"]
        XCTAssert(send.waitForExistence(timeout: 5), "no send button")
        // Home waits for the PC's workspace before it sends
        send.tapWhenStill(in: app)
    }

    /// n answers with their Copy button
    private func copies(_ n: Int) -> Bool {
        let copy = app.buttons.matching(NSPredicate(format: "label ==[c] 'Copy'"))
        let end = Date().addingTimeInterval(real ? 180 : 40)
        while Date() < end {
            if copy.count >= n { return true }
            sleep(1)
        }
        return false
    }

    private func shot(_ name: String) {
        let picture = XCTAttachment(screenshot: app.screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
    }

    private func note(_ text: String) {
        print("SCEN \(name) \(text)")
    }
}
