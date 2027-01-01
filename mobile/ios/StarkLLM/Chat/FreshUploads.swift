import Foundation

/// The documents attached in a chat's question field since its last answer (the Android app's FreshUploads.kt). They go with
/// the next question, so that the PC looks at them first. With none the field is left out and the PC decides on its own, as
/// for photos taken on the start page and files shared from other apps.
struct FreshUploads: Equatable {
    /// the engine takes at most this many (backend chat.py, fresh_document_ids)
    static let max = 20

    struct Document: Equatable, Identifiable {
        let id: Int
        let name: String
    }

    private(set) var documents: [Document] = []
    var ids: [Int] { documents.map(\.id) }

    /// the document arrived on the PC
    mutating func add(_ id: Int, name: String = "") {
        guard id > 0 else { return }
        documents = Array((documents.filter { $0.id != id } + [Document(id: id, name: name)]).suffix(Self.max))
    }

    /// nil when there are none
    var toSend: [Int]? { ids.isEmpty ? nil : ids }

    /// the answer came: these went with it; documents that arrived meanwhile stay for the next question
    mutating func answered(with sent: [Int]?) {
        guard let sent else { return }
        documents.removeAll { sent.contains($0.id) }
    }
}
