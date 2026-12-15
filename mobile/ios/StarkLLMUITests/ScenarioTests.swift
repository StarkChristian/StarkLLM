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

    /// M11: a chat deleted from the workspace's list is gone after the confirmation
    func testM11DeleteChat() {
        app.launch()
        // there is at least one chat to delete
        ask("A chat to delete")
        XCTAssert(copies(1), "no answer")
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
        let first = rows.firstMatch
        let title = first.buttons.firstMatch.label
        let same = app.buttons.matching(NSPredicate(format: "label == %@", title))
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
        send.tap()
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
