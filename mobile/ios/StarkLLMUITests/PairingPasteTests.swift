import UIKit
import XCTest

/// The pairing screen's paste button: a link that the PC's "Copy link" put on the clipboard goes the way of a scanned
/// QR code. Not part of CI (scheme StarkLLMAudit); runs on a simulator.
@MainActor
final class PairingPasteTests: XCTestCase {
    private let app = XCUIApplication()
    private static let fingerprint = "Ab-_" + String(repeating: "x", count: 39)
    private static let code = "c0DE_-" + String(repeating: "z", count: 16)

    override func setUp() {
        continueAfterFailure = false
        app.launchArguments = ["-StarkDemo", "NO", "-AppleLanguages", "(en)", "-AppleLocale", "en"]
    }

    func testPastedLinkIsConfirmed() {
        UIPasteboard.general.string =
            "starkllm://pair?v=1&n=Paste+Test+PC&a=192.168.0.47&p=47615&f=\(Self.fingerprint)&c=\(Self.code)"
        openPairing()
        app.buttons["paste_pairing_link"].tap()
        XCTAssert(app.buttons["Pair"].waitForExistence(timeout: 5), "the pasted link was not taken")
        XCTAssert(app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'Paste Test PC'")).firstMatch.exists,
                  "the PC's name is not shown")
        app.buttons["Cancel"].firstMatch.tap()
    }

    func testOtherTextIsRefused() {
        UIPasteboard.general.string = "https://example.com/not-a-pairing-link"
        openPairing()
        app.buttons["paste_pairing_link"].tap()
        XCTAssert(app.staticTexts.containing(NSPredicate(format: "label CONTAINS[c] 'StarkLLM'")).firstMatch.waitForExistence(timeout: 5))
        XCTAssertFalse(app.buttons["Pair"].exists, "other text must not lead to pairing")
    }

    /// not paired: the welcome screen's scan button; paired: This PC > add a PC
    private func openPairing() {
        app.launch()
        let scan = app.buttons["Scan QR code"]
        if scan.waitForExistence(timeout: 10) {
            scan.tap()
        } else {
            app.tabBars.buttons.element(boundBy: 2).tap()
            let plus = app.cells.containing(.image, identifier: "plus").firstMatch
            for _ in 0..<6 where !plus.exists || !plus.isHittable { app.swipeUp() }
            plus.tap()
        }
        // the simulator has no camera: iOS may ask once
        let allow = XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons.matching(NSPredicate(format: "label IN {'OK', 'Allow'}")).firstMatch
        if allow.waitForExistence(timeout: 2) { allow.tap() }
        XCTAssert(app.buttons["paste_pairing_link"].waitForExistence(timeout: 10), "no paste button on the pairing screen")
        let picture = XCTAttachment(screenshot: app.screenshot())
        picture.name = "pairing"
        picture.lifetime = .keepAlways
        add(picture)
    }

    /// a picture of the pairing screen in PASTE_LANG (the screen only: the labels above are English)
    func testPictureInLanguage() throws {
        let language = try XCTUnwrap(ProcessInfo.processInfo.environment["PASTE_LANG"], "PASTE_LANG is not set")
        app.launchArguments = ["-StarkDemo", "NO", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        app.launch()
        sleep(3)
        let first = app.buttons.element(boundBy: 0)
        XCTAssert(first.waitForExistence(timeout: 10))
        // the welcome screen's main button opens the pairing screen
        app.buttons.matching(NSPredicate(format: "label CONTAINS 'QR'")).firstMatch.tap()
        XCTAssert(app.buttons["paste_pairing_link"].waitForExistence(timeout: 10))
        let picture = XCTAttachment(screenshot: app.screenshot())
        picture.name = "pairing-\(language)"
        picture.lifetime = .keepAlways
        add(picture)
    }
}
