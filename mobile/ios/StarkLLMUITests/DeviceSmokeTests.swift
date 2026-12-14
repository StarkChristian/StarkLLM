import XCTest

/// Smoke tests on a real iPhone against a real PC (not part of CI; scheme StarkLLMAudit, see README.md). Settings come
/// from the environment of the test run (`TEST_RUNNER_` + the name on the xcodebuild command line):
/// - SMOKE_PAIR_URL: the PC's pairing link (the text of its QR code); testPair pairs with it instead of a camera scan.
/// - SMOKE_QUESTION, SMOKE_WAIT: the question of testAskThePC and the seconds to wait for its answer (default 120).
/// - SMOKE_PDF_URL: a PDF that Safari opens and shares to StarkLLM in testShareAPDF.
/// The phone's own language may be any: the app runs in English, Springboard and Safari are found by role and position.
@MainActor
final class DeviceSmokeTests: XCTestCase {
    private let app = XCUIApplication()
    private let env = ProcessInfo.processInfo.environment

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "NO", "-AppleLanguages", "(en)", "-AppleLocale", "en"]
    }

    func testPair() throws {
        let url = try XCTUnwrap(env["SMOKE_PAIR_URL"].flatMap { $0.isEmpty ? nil : $0 }, "SMOKE_PAIR_URL is not set")
        app.launchArguments += ["-StarkPairURL", url]
        app.launch()
        // not paired yet: the welcome screen's scan button; paired: This PC > add a PC
        let scan = app.buttons["Scan QR code"]
        if !scan.waitForExistence(timeout: 8) {
            tab(2)
            let plus = app.cells.containing(.image, identifier: "plus").firstMatch
            for _ in 0..<6 where !plus.exists || !plus.isHittable { app.swipeUp() }
            XCTAssert(plus.exists, "no 'add a PC' row")
            plus.tap()
        } else {
            scan.tap()
        }
        let pair = app.buttons["Pair"]
        XCTAssert(pair.waitForExistence(timeout: 10), "the pairing link was not taken")
        shot("pair-1-confirm")
        pair.tap()
        // "Close" is twice on the result: in the bar and under it
        let close = app.buttons.matching(identifier: "Close").firstMatch
        XCTAssert(close.waitForExistence(timeout: 30), "not paired after 30 s")
        shot("pair-2-paired")
        close.tap()
        note("paired")
    }

    func testAskThePC() throws {
        app.launch()
        XCTAssert(app.buttons.firstMatch.waitForExistence(timeout: 20))
        sleep(3)
        shot("1-home")
        let field = app.textViews.firstMatch.exists ? app.textViews.firstMatch : app.textFields.firstMatch
        XCTAssert(field.waitForExistence(timeout: 10), "no question field")
        field.tap()
        field.typeText(env["SMOKE_QUESTION"] ?? "Which documents do I have? Answer in one sentence.")
        let send = app.buttons["arrow.up"]
        XCTAssert(send.waitForExistence(timeout: 5), "no send button")
        send.tap()
        let start = Date()
        sleep(2)
        shot("2-asked")
        // the answer is done when its copy button is there
        let copy = app.buttons.matching(NSPredicate(format: "label ==[c] 'Copy'")).firstMatch
        let wait = Double(env["SMOKE_WAIT"] ?? "") ?? 120
        let done = copy.waitForExistence(timeout: wait)
        shot("3-answer")
        note("answer: \(done ? "done" : "not done") after \(Int(Date().timeIntervalSince(start))) s")
        XCTAssert(done, "no answer after \(Int(wait)) s")
    }

    /// The deadlines widget, added to the home screen through Springboard's edit mode
    /// #482: the phone on mobile data reaches the PC the direct way (or through the relay). Wi-Fi goes off through
    /// Control Center and comes back on at the end, also when the test fails. Run it only while the Mac reaches the
    /// phone over USB: without Wi-Fi the Mac loses a phone it reaches over the network.
    func testAwayOnMobileData() throws {
        addTeardownBlock { [self] in setWiFi(on: true) }
        app.launch()
        let home = app.staticTexts.matching(NSPredicate(format: "label BEGINSWITH 'Connected'")).firstMatch
        XCTAssert(home.waitForExistence(timeout: 30), "not connected at home")
        note("at home: \(home.label)")
        setWiFi(on: false)
        app.terminate()
        sleep(5)
        app.launch()
        let away = app.staticTexts.matching(NSPredicate(format: "label CONTAINS 'away'")).firstMatch
        let start = Date()
        let reached = away.waitForExistence(timeout: Double(env["SMOKE_AWAY_WAIT"] ?? "") ?? 90)
        shot("away-1-home")
        note("away: \(reached ? away.label : "not reached") after \(Int(Date().timeIntervalSince(start))) s")
        XCTAssert(reached, "the PC was not reached on mobile data")
        // the home screen asks only once the PC's workspace is loaded: its deadlines come with it
        let loaded = app.staticTexts["Deadlines"]
        let found = loaded.waitForExistence(timeout: 150)
        shot("away-2-loaded")
        note("workspace and deadlines: \(found ? "loaded" : "not loaded") after \(Int(Date().timeIntervalSince(start))) s, \(away.label)")
        XCTAssert(found, "the PC's workspace did not load on mobile data")
        try testAskThePC()
    }

    /// Control Center's Wi-Fi tile (an "other" element, not a button); its value says on or off in the phone's language
    private func setWiFi(on: Bool) {
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let window = springboard.windows.firstMatch
        window.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.005))
            .press(forDuration: 0.1, thenDragTo: window.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.6)))
        let wifi = springboard.descendants(matching: .any)["wifi-button"]
        guard wifi.waitForExistence(timeout: 5) else { shot("control-center"); XCTFail("no Wi-Fi button"); return }
        let isOn = ["1", "On", "Ein"].contains(wifi.value as? String ?? "")
        if isOn != on { wifi.tap(); sleep(2) }
        note("Wi-Fi \(on ? "on" : "off"): value \(wifi.value ?? "?")")
        shot("wifi-\(on ? "on" : "off")")
        XCUIDevice.shared.press(.home)
        sleep(on ? 8 : 3)
    }

    func testWidget() throws {
        app.launch()           // the widget's data comes from the app
        sleep(5)
        let board = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        XCUIDevice.shared.press(.home)
        sleep(1)
        // a long press on an empty place: the icons wiggle and the edit buttons come
        board.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.62)).press(forDuration: 2)
        sleep(1)
        shot("widget-1-edit")
        // "Edit" (top left) opens a menu with "Add Widget"; older systems show a plus button
        let edit = board.buttons.matching(NSPredicate(format: "label IN {'Edit', 'Bearbeiten'}")).firstMatch
        if edit.waitForExistence(timeout: 3) {
            edit.tap()
            let add = board.buttons.matching(NSPredicate(format: "label IN {'Add Widget', 'Widget hinzufügen'}")).firstMatch
            XCTAssert(add.waitForExistence(timeout: 3), "no 'Add Widget'")
            add.tap()
        } else {
            board.buttons.matching(NSPredicate(format: "label IN {'Add', 'Hinzufügen'}")).firstMatch.tap()
        }
        let search = board.searchFields.firstMatch
        XCTAssert(search.waitForExistence(timeout: 5), "no widget search")
        search.tap()
        search.typeText("StarkLLM")
        sleep(2)
        shot("widget-2-search")
        let result = board.cells.matching(NSPredicate(format: "label CONTAINS[c] 'StarkLLM'")).firstMatch
        let other = board.buttons.matching(NSPredicate(format: "label CONTAINS[c] 'StarkLLM'")).firstMatch
        XCTAssert(result.waitForExistence(timeout: 5) || other.exists, "StarkLLM is not in the widget gallery")
        (result.exists ? result : other).tap()
        sleep(2)
        shot("widget-3-gallery")
        // the gallery's big button: its label may carry the plus symbol, and it is not always a button element
        let addWidget = board.descendants(matching: .any)
            .matching(NSPredicate(format: "label ENDSWITH 'Add Widget' OR label ENDSWITH 'Widget hinzufügen'")).element(boundBy: 0)
        XCTAssert(addWidget.waitForExistence(timeout: 5), "no 'Add Widget' button for StarkLLM")
        addWidget.tap()
        sleep(2)
        // leave edit mode
        let done = board.buttons.matching(NSPredicate(format: "label IN {'Done', 'Fertig'}")).firstMatch
        if done.exists { done.tap() } else { XCUIDevice.shared.press(.home) }
        sleep(3)
        shot("widget-4-home")
        let widget = board.otherElements.matching(NSPredicate(format: "label CONTAINS[c] 'StarkLLM' OR identifier CONTAINS[c] 'starkllm'")).firstMatch
        note("widget on the home screen: \(widget.exists)")
    }

    /// A PDF saved to Files (from Safari, served by the test's Mac), shared from Files to StarkLLM, sent to the paired
    /// PC. Files, as a person does: Safari's own share of a PDF page carries the page's address too, and StarkLLM's share
    /// extension takes only a file or a picture.
    func testShareAPDF() throws {
        let url = try XCTUnwrap(env["SMOKE_PDF_URL"].flatMap { $0.isEmpty ? nil : $0 }, "SMOKE_PDF_URL is not set")
        let name = URL(string: url)!.deletingPathExtension().lastPathComponent
        let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
        safari.terminate()
        safari.open(URL(string: url)!)
        sleep(5)
        safari.activate()
        sleep(2)
        shot("share-1-safari")
        let share = safari.descendants(matching: .any)
            .matching(NSPredicate(format: "label IN {'Share', 'Teilen'} OR identifier == 'ShareButton'")).element(boundBy: 0)
        if !share.waitForExistence(timeout: 3) {
            // the compact tab bar keeps Share in the page menu, the button left of the address
            let menu = safari.buttons.matching(NSPredicate(format: "label CONTAINS[c] 'menu' OR label CONTAINS[c] 'menü'")).firstMatch
            if menu.waitForExistence(timeout: 3) { menu.tap() }
        }
        XCTAssert(share.waitForExistence(timeout: 5), "no share button in Safari")
        share.tap()
        sleep(2)
        // "Save to Files", then the picker's Save (an earlier copy is replaced)
        let toFiles = safari.descendants(matching: .any)
            .matching(NSPredicate(format: "label IN {'Save to Files', 'In Dateien sichern'}")).element(boundBy: 0)
        if !toFiles.waitForExistence(timeout: 3) { scrollDown(safari) }
        XCTAssert(toFiles.waitForExistence(timeout: 3), "no 'Save to Files'")
        toFiles.tap()
        sleep(3)
        shot("share-2-files-picker")
        let save = safari.buttons.matching(NSPredicate(format: "label IN {'Save', 'Sichern'}")).firstMatch
        XCTAssert(save.waitForExistence(timeout: 10), "no Save in the Files picker")
        save.tap()
        sleep(2)
        let replace = safari.buttons.matching(NSPredicate(format: "label IN {'Replace', 'Ersetzen'}")).firstMatch
        if replace.waitForExistence(timeout: 2) { replace.tap(); sleep(1) }

        let files = XCUIApplication(bundleIdentifier: "com.apple.DocumentsApp")
        files.launch()
        sleep(3)
        // a copy from an earlier run: Files asks there whether to replace it
        let again = files.descendants(matching: .any).matching(NSPredicate(format: "label IN {'Replace', 'Ersetzen'}")).element(boundBy: 0)
        if again.waitForExistence(timeout: 6) { again.tap(); sleep(2) }
        let recents = files.buttons.matching(NSPredicate(format: "label IN {'Recents', 'Zuletzt benutzt', 'Zuletzt'}")).firstMatch
        if recents.waitForExistence(timeout: 5) { recents.tap(); sleep(2) }
        let file = files.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH %@", name)).element(boundBy: 0)
        XCTAssert(file.waitForExistence(timeout: 10), "the PDF is not in Files' recent files")
        shot("share-3-files")
        file.press(forDuration: 1.2)
        let fileShare = files.descendants(matching: .any).matching(NSPredicate(format: "label IN {'Share', 'Teilen'}")).element(boundBy: 0)
        XCTAssert(fileShare.waitForExistence(timeout: 5), "no Share in the file's menu")
        fileShare.tap()
        sleep(2)
        shot("share-4-sheet")
        XCTAssert(pickStarkLLM(in: files), "StarkLLM is not in the share sheet")
        sleep(3)
        shot("share-5-starkllm")
        // the share sheet is in the phone's language, not the app's (English and German here)
        let send = files.buttons.matching(NSPredicate(format: "label IN {'Send', 'Senden'}")).firstMatch
        XCTAssert(send.waitForExistence(timeout: 20), "the StarkLLM sheet has no Send button")
        send.tap()
        let close = files.buttons.matching(NSPredicate(format: "label IN {'Close', 'Schließen'}")).firstMatch
        let sent = close.waitForExistence(timeout: 60)
        shot("share-6-sent")
        note("share: \(sent ? "sent" : "not sent after 60 s")")
        XCTAssert(sent, "the file was not sent")
        close.tap()
    }

    /// In a share sheet: StarkLLM in the row of apps, else in the list behind "More"
    private func pickStarkLLM(in host: XCUIApplication) -> Bool {
        let target = host.descendants(matching: .any).matching(NSPredicate(format: "label == 'StarkLLM'")).firstMatch
        let found = { target.exists && target.isHittable }
        if !found() {
            let cells = host.descendants(matching: .cell).matching(identifier: "shareCell")
            let y = cells.firstMatch.exists ? cells.firstMatch.frame.midY : 0
            let origin = host.coordinate(withNormalizedOffset: .zero), width = host.frame.width
            for _ in 0..<8 where y > 0 && !found() {
                origin.withOffset(CGVector(dx: width * 0.85, dy: y)).press(forDuration: 0.05, thenDragTo: origin.withOffset(CGVector(dx: width * 0.15, dy: y)))
                sleep(1)
            }
            let more = cells.matching(NSPredicate(format: "label IN {'More', 'Mehr'}")).firstMatch
            if !found(), more.exists {
                more.tap()
                sleep(2)
                for _ in 0..<8 where !found() { scrollDown(host) }
            }
        }
        guard found() else { return false }
        target.tap()
        return true
    }

    private func scrollDown(_ host: XCUIApplication) {
        let origin = host.coordinate(withNormalizedOffset: .zero)
        origin.withOffset(CGVector(dx: host.frame.width / 2, dy: host.frame.height * 0.8))
            .press(forDuration: 0.05, thenDragTo: origin.withOffset(CGVector(dx: host.frame.width / 2, dy: host.frame.height * 0.3)))
        sleep(1)
    }

    private func tab(_ i: Int) {
        let bar = app.tabBars.buttons
        if bar.count > i { bar.element(boundBy: i).tap(); sleep(1) }
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = name
        a.lifetime = .keepAlways
        add(a)
    }

    private func note(_ text: String) {
        let a = XCTAttachment(string: text)
        a.name = "note"
        a.lifetime = .keepAlways
        add(a)
        print("SMOKE \(text)")
    }
}
