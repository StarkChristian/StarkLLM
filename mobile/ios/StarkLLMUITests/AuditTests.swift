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
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoUnverified", "YES", "-StarkDemoLevel", "manage", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        let landscape = env["AUDIT_LANDSCAPE"] == "1"
        app.launchArguments += (env["AUDIT_ARGS"] ?? "").split(separator: " ").map(String.init)
        app.launch()
        XCUIDevice.shared.orientation = landscape ? .landscapeLeft : .portrait
        defer { XCUIDevice.shared.orientation = .portrait }
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 60))
        sleep(2)
        check("home")
        app.swipeUp()
        check("home-end")
        app.openMenu()
        check("menu")
        for (place, name) in [(XCUIApplication.Place.documents, "documents"), (.deadlines, "deadlines"), (.pc, "this-pc"), (.privacy, "privacy"), (.settings, "settings")] {
            app.go(to: place)
            check(name)
            app.swipeUp()
            check(name + "-end")
        }
        let calCell = app.cells.containing(.image, identifier: "calendar").firstMatch
        for _ in 0..<3 { app.swipeDown() }
        for _ in 0..<8 where !calCell.exists || !calCell.isHittable { app.swipeUp(velocity: .slow) }
        if calCell.exists { calCell.tap(); sleep(1); check("calendar"); app.navigationBars.buttons.element(boundBy: 0).tap(); sleep(1) }
        app.go(to: .pc)
        let plus = app.cells.containing(.image, identifier: "plus").firstMatch
        for _ in 0..<6 where !plus.exists || !plus.isHittable { app.swipeUp() }
        check("this-pc-pcs")
        if plus.exists { plus.tap(); sleep(2); check("pairing"); app.swipeDown(velocity: .fast); sleep(1)
            if app.buttons["menu_button"].exists, !app.buttons["menu_button"].isHittable { app.navigationBars.buttons.firstMatch.tap() } }
        app.go(to: .home)
        app.swipeDown()
        app.swipeDown()
        ask()
        sleep(6)
        check("chat")
        report()
        more(env)
        let all = found.joined(separator: "\n")
        let text = XCTAttachment(string: all)
        text.name = "issues"
        text.lifetime = .keepAlways
        add(text)
        print("AUDIT-BEGIN \(language) \(size) dark=\(dark)\n\(all)\nAUDIT-END")
    }

    /// both pages of "Report this answer"
    private func report() {
        func reach(_ id: String) -> XCUIElement {
            let element = app.buttons[id].firstMatch
            for _ in 0..<12 where !element.exists || !element.isHittable { app.swipeUp(velocity: .slow) }
            return element
        }
        let button = reach("report")
        guard button.exists else { return }
        button.tap()
        sleep(2)
        check("report")
        reach("report_wrong").tap()
        app.buttons["report_send"].tap()
        sleep(2)
        check("report-done")
        app.buttons["report_close"].tap()
        sleep(1)
    }

    private func ask() {
        let field = app.questionField()
        field.tap()
        field.typeText("How much do I have to pay?")
        check("home-typing", audit: false)
        // the send button comes in with the first letter: at the largest text sizes that takes a moment
        let send = app.buttons["arrow.up"]
        if send.waitForExistence(timeout: 5) { send.tapWhenStill(in: app) }
    }

    /// Pictures of Home and a chat after turning the simulator, there and back
    func testRotation() {
        continueAfterFailure = true
        let env = ProcessInfo.processInfo.environment
        let language = env["AUDIT_LANG"] ?? "en", size = env["AUDIT_SIZE"] ?? ""
        app.launchArguments = ["-StarkDemo", "YES", "-StarkDemoUnverified", "YES", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        if !size.isEmpty { app.launchArguments += ["-UIPreferredContentSizeCategoryName", size] }
        XCUIDevice.shared.orientation = .portrait
        defer { XCUIDevice.shared.orientation = .portrait }
        func turn(_ name: String) {
            for (to, orientation) in [("landscape", UIDeviceOrientation.landscapeLeft), ("portrait", .portrait), ("landscape-right", .landscapeRight)] {
                XCUIDevice.shared.orientation = orientation
                sleep(2)
                check("\(name)-\(to)", audit: false)
            }
            XCUIDevice.shared.orientation = .portrait
            sleep(1)
        }
        app.launch()
        sleep(3)
        turn("home")
        ask()
        sleep(6)
        check("chat-start", audit: false)
        turn("chat")
        XCUIDevice.shared.orientation = .landscapeLeft
        sleep(2)
        app.swipeDown()
        app.swipeDown()
        sleep(1)
        check("chat-landscape-up", audit: false)
        XCUIDevice.shared.orientation = .portrait
        sleep(2)
        check("chat-portrait-up", audit: false)
    }

    /// the screens behind a button; AUDIT_LABELS: the texts of the buttons in this language, as JSON ({"calendar": "Calendar"})
    private func more(_ env: [String: String]) {
        guard let data = env["AUDIT_LABELS"]?.data(using: .utf8), let labels = try? JSONDecoder().decode([String: String].self, from: data) else { return }
        func button(_ key: String) -> XCUIElement {
            app.buttons.matching(NSPredicate(format: "label CONTAINS %@", labels[key] ?? key)).firstMatch
        }
        /// false: the button was not found
        func open(_ element: XCUIElement, _ name: String) -> Bool {
            for _ in 0..<5 where !element.isHittable { app.swipeUp() }
            guard element.isHittable else { found.append("\(name) | NOT REACHED"); return false }
            element.tap()
            sleep(1)
            check(name)
            return true
        }
        func back() { app.navigationBars.buttons.element(boundBy: 0).tap(); sleep(1) }
        if open(button("model"), "chat-options") { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.95)).tap(); sleep(1) }
        if open(button("attach"), "chat-attach") { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.1)).tap(); sleep(1) }
        back()
        if open(app.buttons["Letters"].firstMatch, "chats") {
            if open(button("new_chat"), "new-chat") { back() }
            back()
        }
        app.go(to: .settings)
        if open(button("calendar"), "calendar") { back() }
        app.go(to: .pc)
        if open(button("action_offline"), "offline-question") { app.alerts.buttons.matching(NSPredicate(format: "label CONTAINS %@", labels["cancel"] ?? "")).firstMatch.tap(); sleep(1) }
        if open(button("unpair_ios"), "unpair-question") { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.12)).tap(); sleep(1) }
        app.launchArguments += ["-StarkDemoOffline", "YES"]
        app.launch()
        sleep(3)
        ask()
        sleep(3)
        check("chat-notice")
        app.go(to: .home)
        sleep(1)
        check("home-notice")
        if let i = app.launchArguments.firstIndex(of: "-StarkDemo") { app.launchArguments[i + 1] = "NO" }
        // the pages of the first start, then how to pair
        app.launchArguments += ["-introSeen", "NO"]
        app.launch()
        sleep(2)
        check("first-start")
        app.launchArguments[app.launchArguments.count - 1] = "YES"
        app.launch()
        sleep(2)
        check("intro")
        app.swipeUp()
        check("intro-end")
        app.launchArguments += ["-appLock", "YES"]
        app.launch()
        sleep(4)
        check("locked")
        // the extensions read the choice from the app group: off again for what runs next
        app.launchArguments = ["-StarkDemo", "YES", "-appLock", "NO"]
        app.launch()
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
                // text that the audit scrolled partly behind the glass of a system bar (or off the screen) reads as faded
                // there: that is where it is passing, not its colours. Listed apart, so the real contrast faults stand out.
                let behind = issue.auditType == .contrast && issue.element.map { self.behindABar($0.frame) } == true
                self.found.append("\(name) | \(issue.compactDescription)\(behind ? " (behind a bar)" : "") | \(issue.detailedDescription.replacingOccurrences(of: "\n", with: " ")) | \(issue.element?.elementType.rawValue ?? 0) '\(issue.element?.label ?? "")' \(issue.element.map { "\($0.frame)" } ?? "")")
                return ProcessInfo.processInfo.environment["AUDIT_KEEP"] != "1"      // 1: Xcode keeps a picture of the element
            }
        } catch {
            found.append("\(name) | audit error \(error)")
        }
    }

    /// a frame that reaches under the navigation bar, or past the edge of the screen
    private func behindABar(_ frame: CGRect) -> Bool {
        let screen = app.windows.firstMatch.frame
        if !screen.contains(frame) { return true }
        let bar = app.navigationBars.firstMatch
        return bar.exists && bar.frame.intersects(frame)
    }
}
