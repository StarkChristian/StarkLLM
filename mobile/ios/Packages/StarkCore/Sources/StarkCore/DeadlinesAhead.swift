import Foundation

/// `GET /api/v1/brief/ahead`: on which days the open deadlines of the next 30 days are to be reminded of, and on which days
/// a hint of the PC starts. Only these days (yyyy-MM-dd) are read: the senders, titles and amounts in the answer are left
/// where they are, so nothing of them can be stored or shown by a reminder that comes without the app.
public struct DeadlinesAhead: Decodable, Equatable, Sendable {
    /// each day once, in order
    public var remindOn: [String]
    public var hintsFrom: [String]

    public init(remindOn: [String], hintsFrom: [String] = []) {
        self.remindOn = remindOn
        self.hintsFrom = hintsFrom
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        let open = try c.value(.deadlines, [Entry]()).filter { $0.done != true }
        remindOn = Set(open.flatMap { $0.days ?? [] }).sorted()
        hintsFrom = Set(try c.value(.hints, [Hint]()).compactMap(\.on)).sorted()
    }

    private enum CodingKeys: String, CodingKey { case deadlines, hints }

    private struct Entry: Decodable {
        let done: Bool?
        let days: [String]?
        enum CodingKeys: String, CodingKey { case done, days = "remind_on" }
    }

    private struct Hint: Decodable { let on: String? }
}
