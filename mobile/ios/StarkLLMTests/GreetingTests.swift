import SwiftUI
import Testing
@testable import StarkLLM

/// The home screen's greeting by the hour: morning, the day, the evening, and the plain "Hello" at night.
@MainActor
struct GreetingTests {
    @Test func byTheHour() {
        for hour in 0...4 { #expect(TodayView.greeting(hour: hour) == "greeting_day", "hour \(hour)") }
        for hour in 5...10 { #expect(TodayView.greeting(hour: hour) == "greeting_morning", "hour \(hour)") }
        for hour in 11...17 { #expect(TodayView.greeting(hour: hour) == "greeting_day", "hour \(hour)") }
        for hour in 18...23 { #expect(TodayView.greeting(hour: hour) == "greeting_evening", "hour \(hour)") }
    }
}
