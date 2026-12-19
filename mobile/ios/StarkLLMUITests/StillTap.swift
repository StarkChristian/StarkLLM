import XCTest

extension XCUIElement {
    /// Taps when the element has stopped moving. On a simulator the keyboard can come up after the text was typed: Send
    /// then moves up between the moment it is found and the tap, which lands on the keyboard instead.
    @MainActor
    func tapWhenStill(in app: XCUIApplication, file: StaticString = #filePath, line: UInt = #line) {
        XCTAssert(waitForExistence(timeout: 5), "nothing to tap", file: file, line: line)
        _ = app.keyboards.firstMatch.waitForExistence(timeout: 4)
        var last = CGRect.null
        for _ in 0..<12 {
            let now = frame
            if now == last { break }
            last = now
            usleep(400_000)
        }
        tap()
    }
}
