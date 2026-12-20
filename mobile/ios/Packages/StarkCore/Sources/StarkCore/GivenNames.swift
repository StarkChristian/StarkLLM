import Foundation

/// Names the app on the PC gives itself. It stores them in English ("New Chat", "Workspace 3") and every device shows
/// them in its own language (the Android app's `GivenNames.kt`). A name the user wrote is never changed.
public enum GivenNames {
    /// whether a chat has no title of its own yet
    public static func isGiven(title: String) -> Bool {
        ["", "New Chat", "Untitled Chat"].contains(title.trimmingCharacters(in: .whitespaces))
    }

    /// the number of a workspace the PC named ("3" of "Workspace 3"); nil: the user named it
    public static func workspaceNumber(_ name: String) -> String? {
        let start = "Workspace "
        guard name.hasPrefix(start) else { return nil }
        let number = name.dropFirst(start.count)
        return (1...4).contains(number.count) && number.allSatisfy { ("0"..."9").contains($0) } ? String(number) : nil
    }
}
