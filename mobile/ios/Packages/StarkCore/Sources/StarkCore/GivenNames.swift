import Foundation

/// Names the app on the PC gives itself. Every device shows them in its own language (the PC's page:
/// `utils/givenNames.js`, the Android app's `GivenNames.kt`). "New Chat" and "Workspace 3" are stored in English, the
/// first workspace ("My documents") in the language StarkLLM on the PC had then. A name the user wrote is never
/// changed. The tables are the same as on the PC (`givenNames.test.mjs`).
public enum GivenNames {
    static let myDocuments: Set<String> = [
        "My documents", "Meine Dokumente", "Mes documents", "Mis documentos", "I miei documenti", "Belgelerim",
        "\u{0645}\u{0633}\u{062A}\u{0646}\u{062F}\u{0627}\u{062A}\u{064A}",
        "\u{0627}\u{0633}\u{0646}\u{0627}\u{062F} \u{0645}\u{0646}", "\u{6211}\u{7684}\u{6587}\u{6863}",
        "\u{30DE}\u{30A4}\u{30C9}\u{30AD}\u{30E5}\u{30E1}\u{30F3}\u{30C8}",
    ]
    static let newChat: Set<String> = [
        "New Chat", "Neuer Chat", "Nouvelle conversation", "Nueva conversaci\u{00F3}n", "Nuova chat",
        "Yeni Sohbet", "\u{0645}\u{062D}\u{0627}\u{062F}\u{062B}\u{0629} \u{062C}\u{062F}\u{064A}\u{062F}\u{0629}",
        "\u{06AF}\u{0641}\u{062A}\u{06AF}\u{0648}\u{06CC} \u{062C}\u{062F}\u{06CC}\u{062F}",
        "\u{65B0}\u{5BF9}\u{8BDD}", "\u{65B0}\u{3057}\u{3044}\u{30C1}\u{30E3}\u{30C3}\u{30C8}",
    ]

    /// whether a chat has no title of its own yet
    public static func isGiven(title: String) -> Bool {
        let title = title.trimmingCharacters(in: .whitespaces)
        return title.isEmpty || title == "Untitled Chat" || newChat.contains(title)
    }

    /// whether the PC named the chat after a picture without words ("Image")
    public static func isPicture(title: String) -> Bool { title == "Image" }

    /// whether this is the first workspace as the PC named it, in any language
    public static func isMyDocuments(_ name: String) -> Bool { myDocuments.contains(name) }

    /// the number of a workspace the PC named ("3" of "Workspace 3"); nil: the user named it
    public static func workspaceNumber(_ name: String) -> String? {
        let start = "Workspace "
        guard name.hasPrefix(start) else { return nil }
        let number = name.dropFirst(start.count)
        return (1...4).contains(number.count) && number.allSatisfy { ("0"..."9").contains($0) } ? String(number) : nil
    }
}
