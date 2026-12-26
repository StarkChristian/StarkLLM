import Foundation
import Testing
@testable import StarkCore

struct DeadlinesAheadTests {
    private func read(_ json: String) throws -> DeadlinesAhead { try JSONDecoder().decode(DeadlinesAhead.self, from: Data(json.utf8)) }

    @Test func onlyTheDaysAreRead() throws {
        let ahead = try read(#"""
        {"today":"2027-01-01","until":"2027-01-31","days":30,"hints_on":true,"deadlines":[
        {"key":"d:3f9a0c1e7b2d4a6f8e1c0b9d7a5f3e21","date":"2027-01-21","time":null,"kind":"deadline","workspace_id":3,"days":20,
         "state":"upcoming","notice":true,"reminders":[],"done":false,"remind_on":["2027-01-18","2027-01-21"]},
        {"key":"d:00000000000000000000000000000002","date":"2027-01-03","time":"10:30","kind":"deadline","workspace_id":3,"days":2,
         "state":"soon","notice":false,"reminders":[7,1],"done":false,"remind_on":["2027-01-02","2027-01-18"]},
        {"key":"d:00000000000000000000000000000003","date":"2027-01-09","done":true,"remind_on":["2027-01-06"]}],
        "hints":[{"in_days":3,"on":"2027-01-04","key":"overdue|d:00000000000000000000000000000002","kind":"overdue","stage":0,
         "deadline_key":"d:00000000000000000000000000000002","date":"2027-01-03","action":null},
        {"in_days":0,"on":"2027-01-01","key":"notice_ahead|d:3f9a0c1e7b2d4a6f8e1c0b9d7a5f3e21","kind":"notice_ahead","stage":30,
         "deadline_key":"d:3f9a0c1e7b2d4a6f8e1c0b9d7a5f3e21","date":"2027-01-21","action":"cancel"}]}
        """#)
        #expect(ahead.remindOn == ["2027-01-02", "2027-01-18", "2027-01-21"] && ahead.hintsFrom == ["2027-01-01", "2027-01-04"])
        #expect(ahead.deadlines.map(\.key) == ["d:3f9a0c1e7b2d4a6f8e1c0b9d7a5f3e21", "d:00000000000000000000000000000002"], "one is done")
        #expect(ahead.deadlines.map(\.date) == ["2027-01-21", "2027-01-03"])
    }

    /// a PC that sent more would not get it stored or shown
    @Test func contentsAreNotRead() throws {
        let ahead = try read(#"""
        {"deadlines":[{"key":"k","date":"2027-01-03","sender":"Stadtwerke Rheinstadt","title":"Bill","amount":"96,00 EUR","notice":{"count":30},
         "remind_on":["2027-01-02"]}]}
        """#)
        #expect(ahead == DeadlinesAhead([.init(key: "k", date: "2027-01-03", remindOn: ["2027-01-02"])]))
        #expect(!"\(ahead)".contains("Stadtwerke") && !"\(ahead)".contains("96"))
    }

    @Test func nothingAheadAndFieldsLeftOut() throws {
        let none = DeadlinesAhead([])
        #expect(try read(#"{"today":"2027-01-01","until":"2027-01-31","days":30,"hints_on":true,"deadlines":[],"hints":[]}"#) == none)
        #expect(try read(#"{"deadlines":[{"key":"a","remind_on":null}],"hints":[{}]}"#)
            == DeadlinesAhead([.init(key: "a", date: "")]))
        #expect(try read("{}") == none)
    }
}
