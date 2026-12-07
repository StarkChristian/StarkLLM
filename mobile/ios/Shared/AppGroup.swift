import Foundation

/// What the app shares with its extensions (docs/ios-companion-plan.md, 3.2): the list of paired PCs and whether the app
/// lock is on, in the App Group; the device tokens in a Keychain group. The key of the waiting questions stays the app's own.
enum AppGroup {
    static let id = "group.com.starkllm.app"

    static var directory: URL? { FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: id) }
    static var defaults: UserDefaults? { UserDefaults(suiteName: id) }

    /// with the team's prefix, from the build (Info.plist)
    static var keychainGroup: String? { Bundle.main.object(forInfoDictionaryKey: "StarkKeychainGroup") as? String }

    static let lockKey = "appLock"
    /// the app lock is on: an extension asks for the person before it shows anything. Not known counts as on.
    static func lockIsOn(_ defaults: UserDefaults? = defaults) -> Bool { defaults?.object(forKey: lockKey) as? Bool ?? true }
}
