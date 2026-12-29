import Foundation

/// `GET /api/v1/brief/ahead`: on which days the open deadlines of the next 30 days are to be reminded of, and on which days
/// a hint of the PC starts. Of a deadline only its key and days (yyyy-MM-dd) are read. The PC sends no senders, titles or
/// amounts here, and any that came would not be read, so a reminder that comes without the app cannot show or store them.
public struct DeadlinesAhead: Decodable, Equatable, Sendable {
    /// an open deadline
    public struct Entry: Equatable, Sendable {
        /// opaque, and the same each time; the PC sends no amount or name in it
        public var key: String
        public var date: String
        public var remindOn: [String]

        public init(key: String, date: String, remindOn: [String] = []) {
            self.key = key
            self.date = date
            self.remindOn = remindOn
        }
    }

    public var deadlines: [Entry]
    public var hintsFrom: [String]

    public init(_ deadlines: [Entry], hintsFrom: [String] = []) {
        self.deadlines = deadlines
        self.hintsFrom = hintsFrom
    }

    /// each day once, in order
    public var remindOn: [String] { Set(deadlines.flatMap(\.remindOn)).sorted() }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        deadlines = try c.value(.deadlines, [Sent]()).filter { $0.done != true }.map {
            Entry(key: $0.key ?? "", date: $0.date ?? "", remindOn: $0.days ?? [])
        }
        hintsFrom = Set(try c.value(.hints, [Hint]()).compactMap(\.on)).sorted()
    }

    private enum CodingKeys: String, CodingKey { case deadlines, hints }

    private struct Sent: Decodable {
        let key: String?
        let date: String?
        let done: Bool?
        let days: [String]?
        enum CodingKeys: String, CodingKey { case key, date, done, days = "remind_on" }
    }

    private struct Hint: Decodable { let on: String? }
}
