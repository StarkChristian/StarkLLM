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
        app.launchArguments = ["-StarkDemo", "YES"]
        app.launch()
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

    func testWebPageDoesNotOfferStarkLLM() throws {
        let url = try XCTUnwrap(env["SAFARI_PAGE_URL"], "SAFARI_PAGE_URL is not set")
        open(url)
        shareSheet()
        XCTAssertFalse(offersStarkLLM(), "StarkLLM is offered for a web page without a file")
        shot("page-not-offered")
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
