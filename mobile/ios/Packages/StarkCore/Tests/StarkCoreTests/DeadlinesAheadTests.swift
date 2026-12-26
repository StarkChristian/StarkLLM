import Foundation
import Testing
@testable import StarkCore

struct DeadlinesAheadTests {
    private func read(_ json: String) throws -> DeadlinesAhead { try JSONDecoder().decode(DeadlinesAhead.self, from: Data(json.utf8)) }

    @Test func onlyTheDaysAreRead() throws {
        let ahead = try read(#"""
        {"today":"2027-01-01","until":"2027-01-31","days":30,"hints_on":true,"deadlines":[
        {"key":"ws:14:2027-01-21:deadline","keys":["ws:14:2027-01-21:deadline"],"date":"2027-01-21","time":null,"kind":"deadline","amount":null,
         "sender":"Harbour Services Ltd","title":null,"filename":"contract.pdf","workspace_id":3,"days":20,"state":"upcoming",
         "notice":{"count":30},"reminders":[],"done":false,"remind_on":["2027-01-18","2027-01-21"]},
        {"key":"ws:12:2027-01-03:deadline:96.00EUR","date":"2027-01-03","amount":"96,00 EUR","sender":"Stadtwerke Rheinstadt","days":2,
         "state":"soon","notice":null,"reminders":[7,1],"done":false,"remind_on":["2027-01-02","2027-01-18"]},
        {"key":"paid","date":"2027-01-09","done":true,"remind_on":["2027-01-06"]}],
        "hints":[{"in_days":3,"on":"2027-01-04","key":"overdue|ws:12","kind":"overdue","stage":0,"deadline_key":"ws:12","date":"2027-01-03","action":null},
        {"in_days":0,"on":"2027-01-01","key":"notice_ahead|ws:14","kind":"notice_ahead","stage":30,"deadline_key":"ws:14","date":"2027-01-21","action":"cancel"}]}
        """#)
        #expect(ahead.remindOn == ["2027-01-02", "2027-01-18", "2027-01-21"] && ahead.hintsFrom == ["2027-01-01", "2027-01-04"])
        #expect(ahead.deadlines.map(\.key) == ["ws:14:2027-01-21:deadline", "ws:12:2027-01-03:deadline:96.00EUR"], "the paid one is not open")
        #expect(ahead.deadlines.map(\.date) == ["2027-01-21", "2027-01-03"] && ahead.deadlines.allSatisfy(\.older.isEmpty))
        let kept = "\(ahead)"
        #expect(!kept.contains("Harbour") && !kept.contains("Stadtwerke") && !kept.contains("contract"))
    }

    @Test func nothingAheadAndFieldsLeftOut() throws {
        let none = DeadlinesAhead([])
        #expect(try read(#"{"today":"2027-01-01","until":"2027-01-31","days":30,"hints_on":true,"deadlines":[],"hints":[]}"#) == none)
        #expect(try read(#"{"deadlines":[{"key":"a","keys":["a","b"],"remind_on":null}],"hints":[{}]}"#)
            == DeadlinesAhead([.init(key: "a", older: ["b"], date: "")]))
        #expect(try read("{}") == none)
    }
}
