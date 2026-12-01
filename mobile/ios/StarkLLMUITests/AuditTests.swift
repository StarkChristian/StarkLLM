import XCTest

/// Apple's accessibility audit over the screens with demo data, and pictures of them. Not part of CI (scheme StarkLLMAudit,
/// see README.md). Settings from the environment: AUDIT_LANG, AUDIT_SIZE (a UIContentSizeCategory name), AUDIT_DARK.
@MainActor
final class AuditTests: XCTestCase {
    private let app = XCUIApplication()
    private var found: [String] = []

    func testScreens() throws {
        continueAfterFailure = true
        let env = ProcessInfo.processInfo.environment
        let language = env["AUDIT_LANG"] ?? "en", size = env["AUDIT_SIZE"] ?? "", dark = env["AUDIT_DARK"] == "1"
        XCUIDevice.shared.appearance = dark ? .dark : .light
        defer { XCUIDevice.shared.appearance = .light }
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoLevel", "manage", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        let landscape = env["AUDIT_LANDSCAPE"] == "1"
        app.launchArguments += (env["AUDIT_ARGS"] ?? "").split(separator: " ").map(String.init)
        app.launch()
        XCUIDevice.shared.orientation = landscape ? .landscapeLeft : .portrait
        defer { XCUIDevice.shared.orientation = .portrait }
        XCTAssert(app.tabBars.buttons.element(boundBy: 0).waitForExistence(timeout: 15))
        sleep(2)
        check("home")
        app.swipeUp()
        check("home-end")
        for (i, name) in ["deadlines", "this-pc", "settings"].enumerated() {
            app.tabBars.buttons.element(boundBy: i + 1).tap()
            sleep(1)
            check(name)
            app.swipeUp()
            check(name + "-end")
        }
        let calCell = app.cells.containing(.image, identifier: "calendar").firstMatch
        for _ in 0..<3 { app.swipeDown() }
        for _ in 0..<8 where !calCell.exists || !calCell.isHittable { app.swipeUp(velocity: .slow) }
        if calCell.exists { calCell.tap(); sleep(1); check("calendar"); app.navigationBars.buttons.element(boundBy: 0).tap(); sleep(1) }
        app.tabBars.buttons.element(boundBy: 2).tap()
        sleep(1)
        let plus = app.cells.containing(.image, identifier: "plus").firstMatch
        for _ in 0..<6 where !plus.exists || !plus.isHittable { app.swipeUp() }
        check("this-pc-pcs")
        if plus.exists { plus.tap(); sleep(2); check("pairing"); app.swipeDown(velocity: .fast); sleep(1)
            if app.navigationBars.buttons.firstMatch.exists, app.tabBars.buttons.element(boundBy: 0).isHittable == false { app.navigationBars.buttons.firstMatch.tap() } }
        app.tabBars.buttons.element(boundBy: 0).tap()
        app.swipeDown()
        app.swipeDown()
        let field = app.textViews.firstMatch.exists ? app.textViews.firstMatch : app.textFields.firstMatch
        field.tap()
        field.typeText("How much do I have to pay?")
        check("home-typing", audit: false)
        let send = app.buttons["arrow.up"]
        if send.exists { send.tap() }
        sleep(6)
        check("chat")
        let all = found.joined(separator: "\n")
        let text = XCTAttachment(string: all)
        text.name = "issues"
        text.lifetime = .keepAlways
        add(text)
        print("AUDIT-BEGIN \(language) \(size) dark=\(dark)\n\(all)\nAUDIT-END")
    }

    private func check(_ name: String, audit: Bool = true) {
        let picture = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        picture.name = name
        picture.lifetime = .keepAlways
        add(picture)
        if ProcessInfo.processInfo.environment["AUDIT_TREE"] == "1", let snap = try? app.snapshot() {
            func walk(_ e: XCUIElementSnapshot) {
                if !e.label.isEmpty || [.button, .textField, .textView, .switch, .image].contains(e.elementType), e.frame.height > 0 {
                    print("VO \(name) | \(e.elementType.rawValue) | \(e.label) | \(e.value ?? "") | \(Int(e.frame.minX)),\(Int(e.frame.minY)) \(Int(e.frame.width))x\(Int(e.frame.height))")
                }
                e.children.forEach(walk)
            }
            walk(snap)
        }
        guard audit, ProcessInfo.processInfo.environment["AUDIT"] == "1" else { return }
        do {
            try app.performAccessibilityAudit { issue in
                self.found.append("\(name) | \(issue.compactDescription) | \(issue.element?.elementType.rawValue ?? 0) '\(issue.element?.label ?? "")' \(issue.element.map { "\($0.frame)" } ?? "")")
                return true
            }
        } catch {
            found.append("\(name) | audit error \(error)")
        }
    }
}
