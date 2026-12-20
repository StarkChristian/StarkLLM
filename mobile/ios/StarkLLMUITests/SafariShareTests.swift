import XCTest

/// A PDF shared straight from Safari's page share reaches StarkLLM's share extension; a web page alone does not.
/// Safari shares a PDF with the page's address beside the file, which the old dictionary activation rule refused.
/// Not part of CI (scheme StarkLLMAudit); on a simulator, with SAFARI_PDF_URL and SAFARI_PAGE_URL served by the Mac
/// (the simulator reaches the Mac at localhost), for example `python3 -m http.server 8765` in a folder with a PDF.
@MainActor
final class SafariShareTests: XCTestCase {
    private let env = ProcessInfo.processInfo.environment
    private let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")

    override func setUp() {
        continueAfterFailure = false
        // the app once, so its share extension is installed and known
        let app = XCUIApplication()
        // SAFARI_SEND_TO: the file really goes to the paired PC, so the demo is off
        app.launchArguments = ["-StarkDemo", env["SAFARI_SEND_TO"] == nil ? "YES" : "NO"]
        app.launch()
        if env["SAFARI_SEND_TO"] != nil { sleep(4) }
        app.terminate()
    }

    /// On a phone: Wi-Fi on, so Safari reaches the Mac that serves the PDF (Control Center's Wi-Fi tile)
    func testWifiOn() {
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        let window = springboard.windows.firstMatch
        window.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.005))
            .press(forDuration: 0.1, thenDragTo: window.coordinate(withNormalizedOffset: CGVector(dx: 0.9, dy: 0.6)))
        let wifi = springboard.descendants(matching: .any)["wifi-button"]
        XCTAssert(wifi.waitForExistence(timeout: 5), "no Wi-Fi button")
        print("SAFARI wifi before: \(wifi.value ?? "?")")
        if !["1", "On", "Ein"].contains(wifi.value as? String ?? "") { wifi.tap(); sleep(2) }
        print("SAFARI wifi after: \(wifi.value ?? "?")")
        XCUIDevice.shared.press(.home)
        sleep(8)
    }

    func testPDFFromSafariOffersStarkLLM() throws {
        let url = try XCTUnwrap(env["SAFARI_PDF_URL"], "SAFARI_PDF_URL is not set")
        open(url)
        shareSheet()
        XCTAssert(offersStarkLLM(), "StarkLLM is not offered for a PDF shared from Safari")
        shot("pdf-offered")
    }

    /// On a phone (M06): the PDF goes once to the paired PC, into the workspace SAFARI_SEND_TO, which must exist there.
    /// Nothing is sent when that workspace cannot be chosen.
    func testSendPDFToThePC() throws {
        let url = try XCTUnwrap(env["SAFARI_PDF_URL"], "SAFARI_PDF_URL is not set")
        let workspace = try XCTUnwrap(env["SAFARI_SEND_TO"], "SAFARI_SEND_TO is not set")
        open(url)
        shareSheet()
        XCTAssert(offersStarkLLM(), "StarkLLM is not offered")
        safari.descendants(matching: .any).matching(NSPredicate(format: "label == 'StarkLLM'")).firstMatch.tap()
        // the sheet is in the phone's language (English and German here)
        let send = safari.buttons.matching(NSPredicate(format: "label IN {'Send', 'Senden'}")).firstMatch
        XCTAssert(send.waitForExistence(timeout: 40), "the sheet offers no Send")
        let row = safari.descendants(matching: .any).matching(NSPredicate(format: "label == %@", workspace)).firstMatch
        let origin = safari.coordinate(withNormalizedOffset: .zero), size = safari.frame.size
        for _ in 0..<8 where !(row.exists && row.isHittable) {
            origin.withOffset(CGVector(dx: size.width / 2, dy: size.height * 0.8))
                .press(forDuration: 0.05, thenDragTo: origin.withOffset(CGVector(dx: size.width / 2, dy: size.height * 0.5)))
            sleep(1)
        }
        XCTAssert(row.exists && row.isHittable, "the PC has no such workspace")
        row.tap()
        sleep(1)
        let chosen = safari.buttons.matching(NSPredicate(format: "label == %@ AND selected == true", workspace)).firstMatch
        XCTAssert(chosen.exists, "the workspace was not chosen")
        shot("send-ready")
        send.tap()
        let close = safari.buttons.matching(NSPredicate(format: "label IN {'Close', 'Schließen'}")).firstMatch
        XCTAssert(close.waitForExistence(timeout: 60), "not sent after 60 s")
        shot("send-done")
        XCTAssert(safari.staticTexts.matching(NSPredicate(format: "label CONTAINS %@", workspace)).firstMatch.exists, "no word that it was sent")
        close.tap()
    }

    func testWebPageDoesNotOfferStarkLLM() throws {
        let url = try XCTUnwrap(env["SAFARI_PAGE_URL"], "SAFARI_PAGE_URL is not set")
        open(url)
        shareSheet()
        XCTAssertFalse(offersStarkLLM(), "StarkLLM is offered for a web page without a file")
        shot("page-not-offered")
    }

    /// A marked word goes into the question field of a new chat (in the demo). SAFARI_TEXT_URL: a page with one long word
    func testMarkedTextBecomesAQuestion() throws {
        let url = try XCTUnwrap(env["SAFARI_TEXT_URL"], "SAFARI_TEXT_URL is not set")
        open(url)
        let word = safari.webViews.staticTexts.firstMatch
        XCTAssert(word.waitForExistence(timeout: 15), "the page did not load")
        let text = word.label
        word.press(forDuration: 1.2)
        sleep(1)
        shot("marked")
        // "Share" is behind the arrow at the end of the menu, which has no name
        let copy = safari.descendants(matching: .any).matching(NSPredicate(format: "label IN {'Copy', 'Kopieren'}")).firstMatch
        XCTAssert(copy.waitForExistence(timeout: 5), "no menu for the marked text")
        let arrow = safari.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: safari.frame.width * 0.92, dy: copy.frame.midY))
        let share = safari.descendants(matching: .any).matching(NSPredicate(format: "label BEGINSWITH 'Share' OR label BEGINSWITH 'Teilen'")).firstMatch
        for _ in 0..<4 where !(share.exists && share.isHittable) { arrow.tap(); sleep(1) }
        shot("menu")
        share.tap()
        sleep(2)
        XCTAssert(offersStarkLLM(), "StarkLLM is not offered for marked text")
        safari.descendants(matching: .any).matching(NSPredicate(format: "label == 'StarkLLM'")).firstMatch.tap()
        let ask = safari.buttons["share_ask"]
        XCTAssert(ask.waitForExistence(timeout: 15), "the sheet does not offer to ask about the text")
        shot("passage")
        ask.tap()
        sleep(1)
        shot("kept")
        // the app lock is on (a simulator without a passcode stays locked): the text is not taken, and closing the app
        // now loses nothing
        let app = XCUIApplication()
        app.launchArguments = ["-StarkDemo", "YES", "-appLock", "YES"]
        app.launch()
        sleep(5)
        shot("locked")
        XCTAssertFalse(app.buttons["new_chat_in_chat"].exists, "a chat was opened behind the lock")
        XCTAssertFalse(app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@ OR value CONTAINS %@", text, text)).firstMatch.exists,
                       "the text is there behind the lock")
        app.terminate()
        app.launchArguments = ["-StarkDemo", "YES", "-appLock", "NO"]
        app.launch()
        XCTAssert(app.buttons["new_chat_in_chat"].waitForExistence(timeout: 15), "no new chat opened")
        sleep(1)
        shot("in-the-field")
        XCTAssert((app.questionField().value as? String)?.contains(text) == true, "the text is not in the field")
        // only once
        app.terminate()
        app.launch()
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 15), "not on Today the second time")
    }

    // MARK: helpers

    private func open(_ url: String) {
        safari.terminate()
        safari.open(URL(string: url)!)
        _ = safari.wait(for: .runningForeground, timeout: 15)
        sleep(4)
    }

    private func shareSheet() {
        let share = safari.descendants(matching: .any)
            .matching(NSPredicate(format: "label IN {'Share', 'Teilen'} OR identifier == 'ShareButton'")).firstMatch
        if !share.waitForExistence(timeout: 3) {
            // Safari's compact bar hides Share behind the page menu
            let menu = safari.buttons.matching(NSPredicate(format: "label CONTAINS[c] 'menu' OR label CONTAINS[c] 'menü' OR identifier CONTAINS[c] 'menu'")).firstMatch
            if menu.waitForExistence(timeout: 3) { menu.tap() }
        }
        XCTAssert(share.waitForExistence(timeout: 5), "no Share in Safari")
        share.tap()
        XCTAssert(safari.descendants(matching: .cell).matching(identifier: "shareCell").firstMatch.waitForExistence(timeout: 10)
                  || safari.otherElements["ActivityListView"].waitForExistence(timeout: 2), "no share sheet")
        sleep(2)
        shot("sheet")
    }

    /// StarkLLM in the row of apps, else in the list behind "More"
    private func offersStarkLLM() -> Bool {
        let target = safari.descendants(matching: .any).matching(NSPredicate(format: "label == 'StarkLLM'")).firstMatch
        if target.exists { return true }
        let cells = safari.descendants(matching: .cell).matching(identifier: "shareCell")
        if let y = cells.firstMatch.exists ? cells.firstMatch.frame.midY : nil {
            let origin = safari.coordinate(withNormalizedOffset: .zero), width = safari.frame.width
            for _ in 0..<6 where !target.exists {
                origin.withOffset(CGVector(dx: width * 0.85, dy: y)).press(forDuration: 0.05, thenDragTo: origin.withOffset(CGVector(dx: width * 0.15, dy: y)))
                sleep(1)
            }
        }
        let more = safari.descendants(matching: .any).matching(NSPredicate(format: "label IN {'More', 'Mehr'}")).firstMatch
        if !target.exists, more.exists {
            more.tap()
            sleep(2)
            shot("more")
        }
        return target.exists
    }

    private func shot(_ name: String) {
        let a = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        a.name = name
        a.lifetime = .keepAlways
        add(a)
    }
}
