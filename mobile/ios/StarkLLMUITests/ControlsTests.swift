import XCTest

/// Every control on every screen of the demo says what it is and is large enough to touch. Part of
/// scripts/mac-check.sh (scheme StarkLLMAudit), so that a new button without a text, or a tiny one, stops there.
/// Three looks at each screen: the rules in `fault`, over all controls; Apple's audit for touch areas; and Apple's
/// audit for labels, for the controls only (it also calls a file name or a date "not human-readable").
///
/// Not measured, because iOS draws them and widens their touch area itself: the buttons of the navigation bar, the grabber
/// of a sheet and sliders. Nor a link inside a sentence. A text field is one line high in the tree whatever its box is, so
/// the two boxes of the app are tapped at their edge instead.
@MainActor
final class ControlsTests: XCTestCase {
    private let app = XCUIApplication()
    private var faults: [String] = []
    private var controls = 0, screens: [String] = []

    nonisolated static let kinds: Set<XCUIElement.ElementType> = [.button, .link, .switch, .toggle, .textField, .secureTextField, .textView,
                                                                  .slider, .stepper, .segmentedControl, .picker, .menuButton, .popUpButton, .searchField]
    /// Apple's Human Interface Guidelines: 44 x 44 points; half a point for rounding
    nonisolated static let smallest = 43.5

    /// what is wrong with a control, or nil
    nonisolated static func fault(kind: XCUIElement.ElementType, label: String, value: String, placeholder: String, identifier: String, size: CGSize) -> String? {
        let said = [label, value, placeholder].map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
        if said.allSatisfy(\.isEmpty) { return "says nothing" }
        // a picture without a text is read out by the name of its symbol ("arrow.up"); a text that was not found by its key
        if said[0].range(of: #"^[a-z0-9]+([._][a-z0-9]+)+$"#, options: .regularExpression) != nil, !said[0].hasSuffix(".pdf") {
            return "is read out as a name from the code"
        }
        if ![.slider, .link, .textField, .textView, .searchField].contains(kind), size.width < smallest || size.height < smallest {
            return "is too small to touch: \(Int(size.width.rounded())) x \(Int(size.height.rounded()))"
        }
        return nil
    }

    func testEveryControlHasATextAndIsLargeEnough() throws {
        continueAfterFailure = true
        start(["-StarkDemoLevel", "manage", "-StarkDemoUnverified", "YES"])
        XCTAssert(app.buttons["new_chat_button"].waitForExistence(timeout: 60), "the demo did not start")
        look("home", pages: 2)
        app.openMenu()
        look("menu")
        for place in [XCUIApplication.Place.documents, .deadlines, .pc, .privacy, .settings, .help] {
            app.go(to: place)
            look(place.rawValue, pages: 3)
        }
        app.openMenu()
        app.buttons.matching(identifier: "menu_chat").firstMatch.tap()
        XCTAssert(app.buttons["source"].firstMatch.waitForExistence(timeout: 10), "no answer in the chat")
        look("chat", pages: 3)
        let report = app.buttons["report"].firstMatch
        for _ in 0..<6 where !report.isHittable { app.swipeUp(velocity: .slow) }
        report.tap()
        XCTAssert(app.buttons["report_send"].waitForExistence(timeout: 5), "the report page did not open")
        look("report", pages: 2)
        start([])
        app.openMenu()
        app.buttons.matching(identifier: "menu_chat").firstMatch.tap()
        tapEdge(of: app.textFields["Ask about your documents…"], "chat")
        app.openMenu()
        tapEdge(of: app.textFields["menu_search"].firstMatch, "menu")
        start(["-introSeen", "NO"], demo: false)
        look("first start")
        start(["-introSeen", "YES"], demo: false)
        look("pairing", pages: 2)
        start(["-appLock", "YES"])
        look("locked", audits: false)       // iOS's own question for the passcode is in front: Apple's audit does not run then
        start(["-appLock", "NO"])       // the extensions read the choice from the app group: off again for what runs next

        print("CONTROLS \(controls) on \(screens.count) screens: \(screens.joined(separator: ", "))")
        XCTAssert(controls >= 100, "only \(controls) controls were found: the walk did not reach the screens")
        XCTAssert(faults.isEmpty, "\n" + faults.joined(separator: "\n"))
    }

    private func start(_ arguments: [String], demo: Bool = true) {
        app.launchArguments = ["-StarkDemo", demo ? "YES" : "NO", "-AppleLanguages", "(en)", "-AppleLocale", "en"] + arguments
        app.launch()
        _ = app.buttons.firstMatch.waitForExistence(timeout: 20)
        sleep(2)
    }

    private func look(_ name: String, pages: Int = 1, audits: Bool = true) {
        screens.append(name)
        for page in 0..<pages {
            if page > 0 { app.swipeUp() }
            rules(name)
            if audits { audit(name) }
        }
    }

    /// the box around a field is 44 points high and takes the tap too, 18 points above the middle of its line of text
    private func tapEdge(of field: XCUIElement, _ name: String) {
        guard field.waitForExistence(timeout: 5) else { return note("\(name): the field is not there") }
        field.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).withOffset(CGVector(dx: 0, dy: -18)).tap()
        let focused = XCTNSPredicateExpectation(predicate: NSPredicate(format: "hasKeyboardFocus == true"), object: field)
        if XCTWaiter.wait(for: [focused], timeout: 4) != .completed { note("\(name): a tap at the edge of the field does nothing") }
    }

    private func note(_ fault: String) { if !faults.contains(fault) { faults.append(fault) } }

    private func rules(_ name: String) {
        guard let all = try? app.snapshot() else { return note("\(name): could not be read") }
        let screen = all.frame
        /// `said`: it is part of a control that has a text already; `bar`: it is in the navigation bar
        func walk(_ e: XCUIElementSnapshot, said: Bool, bar: Bool, path: String) {
            let isControl = Self.kinds.contains(e.elementType), isBar = bar || e.elementType == .navigationBar
            // cut by the edge of the screen: it is measured on the page where it is whole
            if isControl, !said, e.isEnabled, !e.frame.isEmpty, screen.contains(e.frame), e.label != "Sheet Grabber" {
                controls += 1
                if let fault = Self.fault(kind: e.elementType, label: e.label, value: e.value.map { "\($0)" } ?? "", placeholder: e.placeholderValue ?? "",
                                          identifier: e.identifier, size: isBar ? CGSize(width: 44, height: 44) : e.frame.size) {
                    note("\(name): '\(e.label)' [\(e.identifier)] kind \(e.elementType.rawValue) \(fault) at \(e.frame.integral) in \(path)")
                }
            }
            if e.elementType == .keyboard { return }
            let here = path + "/\(e.elementType.rawValue)\(e.label.isEmpty ? "" : "'\(e.label.prefix(20))'")"
            e.children.forEach { walk($0, said: said || (isControl && !e.label.isEmpty), bar: isBar, path: String(here.suffix(160))) }
        }
        walk(all, said: false, bar: false, path: "")
    }

    private func audit(_ name: String) {
        do {
            try app.performAccessibilityAudit(for: [.hitRegion, .sufficientElementDescription]) { issue in
                let e = issue.element
                let isControl = e.map { Self.kinds.contains($0.elementType) } ?? true
                let isFile = e?.label.hasSuffix(".pdf") == true
                if issue.auditType == .hitRegion || (isControl && !isFile) {
                    self.note("\(name): \(issue.compactDescription): '\(e?.label ?? "")' [\(e?.identifier ?? "")] \(e.map { "\($0.frame)" } ?? "")")
                }
                return true
            }
        } catch { note("\(name): the audit did not run: \(error)") }
    }
}
