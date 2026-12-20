import StarkCore
import Testing

/// Only a name that is, letter for letter, one the PC gives is translated
struct GivenNamesTests {
    @Test func titlesThePCGives() {
        for title in ["", " ", "New Chat", "Untitled Chat", "Neuer Chat", "Nouvelle conversation"] { #expect(GivenNames.isGiven(title: title)) }
        for title in ["New chat", "New Chat 2", "New Chat about taxes", "Steuer", "Image"] { #expect(!GivenNames.isGiven(title: title)) }
    }

    @Test func theFirstWorkspaceInAnyLanguage() {
        for name in ["My documents", "Meine Dokumente", "Mes documents", "Belgelerim", "\u{0627}\u{0633}\u{0646}\u{0627}\u{062F} \u{0645}\u{0646}"] {
            #expect(GivenNames.isMyDocuments(name))
        }
        for name in ["", "My Documents", "meine dokumente", "Meine Dokumente 2026", "Dokumente"] { #expect(!GivenNames.isMyDocuments(name)) }
    }

    @Test func workspacesThePCNames() {
        #expect(GivenNames.workspaceNumber("Workspace 3") == "3")
        for name in ["", "Workspace", "Workspace ", "workspace 3", "My Workspace 3", "Workspace 3b", "Workspace Berlin"] {
            #expect(GivenNames.workspaceNumber(name) == nil)
        }
    }

    @Test func theSearchFindsATitleAsItIsShown() {
        let chats = [ChatSummary(id: 1, title: "New Chat"), ChatSummary(id: 2, title: "Steuer")]
        let found = chatGroups(chats, query: "neuer") { $0 == "New Chat" ? "Neuer Chat" : $0 }
        #expect(found.flatMap(\.chats).map(\.id) == [1])
    }
}
