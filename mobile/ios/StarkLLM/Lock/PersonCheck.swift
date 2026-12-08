import Foundation
import LocalAuthentication

/// Asks for Face ID, Touch ID or the device's passcode; the tests use a stand-in
protocol PersonCheck: Sendable {
    /// a passcode is set on this device
    var available: Bool { get }
    func confirm(_ reason: String) async -> Bool
}

struct DeviceOwnerCheck: PersonCheck {
    var available: Bool { LAContext().canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) }

    func confirm(_ reason: String) async -> Bool {
        (try? await LAContext().evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason)) ?? false
    }
}
