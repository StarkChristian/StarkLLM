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
        for (i, name) in ["deadlines", "this-pc", "settings"].enumerated() {
            tab(i + 1)
            sleep(1)
            check(name)
            app.swipeUp()
            check(name + "-end")
        }
        let calCell = app.cells.containing(.image, identifier: "calendar").firstMatch
        for _ in 0..<3 { app.swipeDown() }
        for _ in 0..<8 where !calCell.exists || !calCell.isHittable { app.swipeUp(velocity: .slow) }
        if calCell.exists { calCell.tap(); sleep(1); check("calendar"); app.navigationBars.buttons.element(boundBy: 0).tap(); sleep(1) }
        tab(2)
        sleep(1)
        let plus = app.cells.containing(.image, identifier: "plus").firstMatch
        for _ in 0..<6 where !plus.exists || !plus.isHittable { app.swipeUp() }
        check("this-pc-pcs")
        if plus.exists { plus.tap(); sleep(2); check("pairing"); app.swipeDown(velocity: .fast); sleep(1)
            if app.navigationBars.buttons.firstMatch.exists, app.buttons["house"].firstMatch.isHittable == false { app.navigationBars.buttons.firstMatch.tap() } }
        tab(0)
        app.swipeDown()
        app.swipeDown()
        ask()
        sleep(6)
        check("chat")
        more(env)
        let all = found.joined(separator: "\n")
        let text = XCTAttachment(string: all)
        text.name = "issues"
        text.lifetime = .keepAlways
        add(text)
        print("AUDIT-BEGIN \(language) \(size) dark=\(dark)\n\(all)\nAUDIT-END")
    }

    /// the iPhone's tab bar, or the iPad's row of tabs at the top (the third tab has no symbol name: it is left of Settings)
    private func tab(_ i: Int) {
        let bar = app.tabBars.buttons
        if bar.count > i { return bar.element(boundBy: i).tap() }
        func find(_ id: String) -> XCUIElement { app.buttons.matching(identifier: id).firstMatch }
        if i != 2 { return find(["house", "calendar", "", "gearshape"][i]).tap() }
        let a = find("calendar").frame, b = find("gearshape").frame
        let x = a.midX < b.midX ? (a.maxX + b.minX) / 2 : (b.maxX + a.minX) / 2
        app.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: x, dy: a.midY)).tap()
    }

    private func ask() {
        let field = app.textViews.firstMatch.exists ? app.textViews.firstMatch : app.textFields.firstMatch
        field.tap()
        field.typeText("How much do I have to pay?")
        check("home-typing", audit: false)
        // the send button comes in with the first letter: at the largest text sizes that takes a moment
        let send = app.buttons["arrow.up"]
        if send.waitForExistence(timeout: 5) { send.tap() }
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
        let tabs = app.tabBars.buttons
        if open(button("model"), "chat-options") { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.95)).tap(); sleep(1) }
        if open(button("attach"), "chat-attach") { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.1)).tap(); sleep(1) }
        back()
        if open(app.buttons["Letters"].firstMatch, "chats") {
            if open(button("new_chat"), "new-chat") { back() }
            back()
        }
        tabs.element(boundBy: 3).tap()
        if open(button("calendar"), "calendar") { back() }
        tabs.element(boundBy: 2).tap()
        if open(button("action_offline"), "offline-question") { app.alerts.buttons.matching(NSPredicate(format: "label CONTAINS %@", labels["cancel"] ?? "")).firstMatch.tap(); sleep(1) }
        if open(button("unpair_ios"), "unpair-question") { app.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.12)).tap(); sleep(1) }
        app.launchArguments += ["-StarkDemoOffline", "YES"]
        app.launch()
        sleep(3)
        ask()
        sleep(3)
        check("home-notice")
        if let i = app.launchArguments.firstIndex(of: "-StarkDemo") { app.launchArguments[i + 1] = "NO" }
        app.launch()
        sleep(2)
        check("intro")
        app.swipeUp()
        check("intro-end")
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

    /// a frame that reaches under the navigation bar or the tab bar, or past the edge of the screen
    private func behindABar(_ frame: CGRect) -> Bool {
        let screen = app.windows.firstMatch.frame
        if !screen.contains(frame) { return true }
        return [app.navigationBars.firstMatch, app.tabBars.firstMatch].contains { $0.exists && $0.frame.intersects(frame) }
    }
}
