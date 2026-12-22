import Foundation
import Testing
@testable import StarkCore

struct PCStatusTests {
    @Test func theStatusOfThePc() throws {
        let s = try JSONDecoder().decode(PCStatus.self, from: Data(#"{"pc_name":"GEEKOM","version":"2.7.0","level":"manage","actions":["backup-now","go-offline"],"backup":{"enabled":true,"running":false,"lastSuccess":1764000000000,"nextDue":null,"lastError":{"code":"failed","at":1}},"protection":{"enabled":true,"passphrase":false},"offline":false}"#.utf8))
        #expect(s.version == "2.7.0" && s.level == "manage" && s.actions == ["backup-now", "go-offline"])
        #expect(s.backup?.enabled == true && s.backup?.lastSuccess == 1_764_000_000_000 && s.backup?.nextDue == nil && s.backup?.failed == true)
        #expect(s.protection?.enabled == true && !s.offline)
        let bare = try JSONDecoder().decode(PCStatus.self, from: Data(#"{"backup":{"lastError":null}}"#.utf8))
        #expect(bare.level == "work" && bare.actions.isEmpty && bare.backup?.failed == false && bare.protection == nil && !bare.offline)
        // the privacy switch on the PC is not on "Connected" (seen just before the PC closes the phone link)
        #expect(try JSONDecoder().decode(PCStatus.self, from: Data(#"{"offline":true}"#.utf8)).offline)
    }

    @Test func theModelOfTheEngine() throws {
        let e = try JSONDecoder().decode(EngineStatus.self, from: Data(#"{"ollama":{"status":"online"},"text_model":{"name":"qwen3:8b","status":"online","error":null}}"#.utf8))
        #expect(e.textModel?.name == "qwen3:8b" && e.textModel?.status == "online")
    }
}
