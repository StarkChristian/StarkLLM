import Foundation
import Security
import StarkCore
import Testing
import UIKit
@testable import StarkLLM

/// "Share" from other apps: what it asks, what it sends, what stays
@MainActor
@Suite(.serialized)
struct ShareTests {
    @Test func theFileGoesIntoTheChosenWorkspaceAndNoCopyStays() async throws {
        let service = FakeChat(), file = try file()
        let model = model(service, file: file)
        await model.start()
        #expect(model.state == .choosing && model.pcName == "PC" && model.fileName == "brief.pdf")
        #expect(service.uploaded.isEmpty, "nothing is sent before Send")
        model.workspaceID = 2
        model.send()
        await until { model.state == .sent(L.format("uploaded", "Books")) }
        #expect(service.uploaded == ["2 brief.pdf application/pdf"])
        #expect(!exists(file))
    }

    @Test func withTheLockOnNothingIsAskedOrSentBeforeThePerson() async throws {
        let service = FakeChat(), check = FakeCheck(), file = try file()
        check.answer = false
        let model = model(service, file: file, locked: true, check: check)
        await model.start()
        #expect(model.state == .locked && model.workspaces.isEmpty && model.fileName.isEmpty)
        model.send()
        #expect(model.state == .locked && service.uploaded.isEmpty)
        check.answer = true
        await model.start()
        #expect(model.state == .choosing && check.asked == 2)
        model.cancel()
        #expect(!exists(file))
    }

    @Test func voiceOverHearsHowItEnded() {
        #expect(ShareView.announcement(.sent("Sent")) == "Sent" && ShareView.announcement(.failed("No")) == "No")
        #expect(ShareView.announcement(.refused("No")) == "No" && ShareView.announcement(.failed("")) == nil)
        #expect(ShareView.announcement(.sending(0)) == String(localized: "uploading") && ShareView.announcement(.sending(0.5)) == nil)
    }

    @Test func withoutATokenItIsClosed() async throws {
        let model = ShareModel(pcName: "", service: nil, lockIsOn: false) { .failure(.unreadable) }
        await model.start()
        #expect(model.state == .refused(String(localized: "share_not_paired_ios")))
    }

    @Test func aDeviceThatMayOnlyAskSendsNothing() async throws {
        let service = FakeChat(), file = try file()
        service.level = "ask"
        let model = model(service, file: file)
        await model.start()
        #expect(model.state == .failed(String(localized: "error_not_allowed_ios")) && !exists(file))
    }

    @Test func aProblemIsSaidAndNoCopyStays() async throws {
        let service = FakeChat(), first = try file()
        service.helloFails = .unreachable
        let one = model(service, file: first)
        await one.start()
        #expect(one.state == .failed(String(localized: "error_unreachable_ios")) && !exists(first))

        let second = try file()
        service.helloFails = nil
        service.uploadFails = .unpaired
        let two = model(service, file: second)
        await two.start()
        two.send()
        await until { two.state == .failed(String(localized: "error_unpaired_ios")) }
        #expect(!exists(second))
    }

    @Test func lockedWhileSendingIsSaid() async throws {
        let service = FakeChat(), file = try file()
        service.fileLost = true
        let model = model(service, file: file)
        await model.start()
        model.send()
        await until { model.state == .failed(String(localized: "upload_lost")) }
        #expect(!exists(file))

        var unpaired = false
        let pc = PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                         prefs: UserDefaults(suiteName: UUID().uuidString)!) { unpaired = true }
        await pc.refresh()
        let upload = UploadModel(name: "a.pdf", workspace: Workspace(id: 1, name: "Letters"))
        upload.start(try self.file(), pc: pc)
        await until { upload.phase == .failed(String(localized: "upload_lost")) }
        #expect(!unpaired && pc.hello != nil && pc.notice == nil, "the PC is there, and paired")
    }

    @Test func closingWhileSendingStopsAndLeavesNothing() async throws {
        let service = FakeChat(), file = try file()
        service.uploadHangs = true
        let model = model(service, file: file)
        await model.start()
        model.send()
        await until { !service.uploaded.isEmpty }
        model.cancel()
        await until { model.state == .failed("") }
        #expect(!exists(file))
    }

    @Test func closedBeforeTheFileIsThereNoCopyStays() async throws {
        let file = try file()
        let model = model(FakeChat(), file: file)
        model.cancel()
        await model.start()
        #expect(model.workspaces.isEmpty)
        let late = ShareModel(pcName: "PC", service: FakeChat(), lockIsOn: false) {
            try? await Task.sleep(for: .milliseconds(50))
            return .success(file)
        }
        let task = Task { await late.start() }
        try await Task.sleep(for: .milliseconds(10))
        late.cancel()
        await task.value
        #expect(!exists(file))
    }

    @Test func theLockIsToldToTheExtension() async {
        let shared = UserDefaults(suiteName: UUID().uuidString)!, own = UserDefaults(suiteName: UUID().uuidString)!
        #expect(AppGroup.lockIsOn(shared), "not known counts as on")
        #expect(AppGroup.lockIsOn(nil))
        let lock = AppLock(prefs: own, shared: shared, check: FakeCheck())
        #expect(!AppGroup.lockIsOn(shared))
        await lock.set(true)
        #expect(AppGroup.lockIsOn(shared))
        await lock.set(false)
        #expect(!AppGroup.lockIsOn(shared))
        own.set(true, forKey: AppGroup.lockKey)
        _ = AppLock(prefs: own, shared: shared, check: FakeCheck())
        #expect(AppGroup.lockIsOn(shared), "a lock of an earlier version")
    }

    @Test func aLeftoverIsRemovedAtTheNextShareUnlessAnotherIsOpen() throws {
        let uploads = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString).appendingPathComponent("uploads")
        let left = uploads.appendingPathComponent("a/brief.pdf")
        func leave() throws {
            try FileManager.default.createDirectory(at: left.deletingLastPathComponent(), withIntermediateDirectories: true)
            try Data("%PDF".utf8).write(to: left)
        }
        func isThere() -> Bool { FileManager.default.fileExists(atPath: left.path) }

        try leave()         // just now: its age does not matter
        var first = ShareCopies(uploads)
        #expect(first != nil && !isThere())
        try leave()         // the copy of the share that is open
        var second = ShareCopies(uploads)
        #expect(second != nil && isThere())
        first = nil
        var third = ShareCopies(uploads)
        #expect(third != nil && isThere(), "the second is still open")
        second = nil
        third = nil         // as when iOS ended them: the lock is gone, the copy is there
        #expect(isThere())
        let last = ShareCopies(uploads)
        #expect(last != nil && !isThere())
    }

    @Test func withoutALockNothingIsCopied() throws {
        let blocked = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try Data().write(to: blocked)
        #expect(ShareCopies(blocked.appendingPathComponent("uploads")) == nil)
    }

    @Test func theCopyIsNotInBackups() throws {
        let file = try file()
        defer { file.delete() }
        #expect(try file.url.resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
    }

    @Test func aLargePhotoIsMadeSmaller() throws {
        let image = UIGraphicsImageRenderer(size: CGSize(width: 300, height: 200), format: {
            let f = UIGraphicsImageRendererFormat()
            f.scale = 1
            return f
        }()).image { $0.fill(CGRect(x: 0, y: 0, width: 300, height: 200)) }
        let heic = try #require(image.heicData())
        let file = try UploadFile.from(imageData: heic, name: "photo", maxPixels: 100)
        defer { file.delete() }
        let small = try #require(UIImage(contentsOfFile: file.url.path))
        #expect(file.name == "photo.jpg" && max(small.size.width, small.size.height) == 100)
    }

    // MARK: a passage of text

    @Test func aPassageWaitsForTheAppAndThePcIsNotAsked() async throws {
        let service = FakeChat(), texts = SharedText(try folder())
        let model = passage("  Rent: 850 euros  ", service, keep: texts.keep)
        await model.start()
        #expect(model.state == .passage("  Rent: 850 euros  ") && service.calls.isEmpty)
        model.ask()
        #expect(model.state == .kept(String(localized: "share_text_kept_ios")))
        #expect(service.calls.isEmpty && service.asked.isEmpty && service.uploaded.isEmpty, "nothing is sent")
        #expect(texts.take() == "Rent: 850 euros" && texts.take() == nil, "once")
    }

    @Test func aPassageCanStillGoAsADocument() async throws {
        let service = FakeChat(), texts = SharedText(try folder()), file = try file()
        let model = passage("Rent", service, file: file, keep: texts.keep)
        await model.start()
        await model.asDocument()
        #expect(model.state == .choosing && texts.take() == nil)
        model.send()
        await until { service.uploaded.count == 1 }
    }

    @Test func aPassageIsNotShownBeforeThePersonOrWithoutAPairing() async throws {
        let check = FakeCheck()
        check.answer = false
        let locked = passage("Rent", FakeChat(), locked: true, check: check) { _ in true }
        await locked.start()
        #expect(locked.state == .locked)
        locked.ask()
        #expect(locked.state == .locked)
        let none = ShareModel(pcName: "", service: nil, lockIsOn: false, text: { "Rent" }) { .failure(.unreadable) }
        await none.start()
        #expect(none.state == .refused(String(localized: "share_not_paired_ios")))
    }

    @Test func aPassageThatCannotBeKeptIsSaid() async throws {
        #expect(!SharedText(nil).keep("Rent") && SharedText(nil).take() == nil)
        let model = passage("Rent", FakeChat()) { _ in false }
        await model.start()
        model.ask()
        #expect(model.state == .failed(String(localized: "share_text_not_kept_ios")))
    }

    @Test func onlyTheNewestPassageIsKeptAndNotInBackups() throws {
        let folder = try folder(), texts = SharedText(folder)
        #expect(texts.keep("old") && texts.keep(String(repeating: "a", count: SharedText.max + 5)))
        let files = try FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: [.isExcludedFromBackupKey])
        #expect(try files.count == 1 && files[0].resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
        #expect(texts.take()?.count == SharedText.max)
        #expect(texts.keep("new"))
        texts.remove()
        #expect(texts.take() == nil)
    }

    private func passage(_ text: String, _ service: FakeChat, file: UploadFile? = nil, locked: Bool = false, check: FakeCheck = FakeCheck(),
                         keep: @escaping (String) -> Bool) -> ShareModel {
        ShareModel(pcName: "PC", service: service, lockIsOn: locked, check: check, text: { text }, keep: keep) {
            file.map { .success($0) } ?? .failure(.unreadable)
        }
    }

    private func folder() throws -> URL {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }

    private func model(_ service: FakeChat, file: UploadFile, locked: Bool = false, check: FakeCheck = FakeCheck()) -> ShareModel {
        ShareModel(pcName: "PC", service: service, lockIsOn: locked, check: check) { .success(file) }
    }

    private func file() throws -> UploadFile {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let url = dir.appendingPathComponent("brief.pdf")
        try Data("%PDF".utf8).write(to: url)
        return try UploadFile.from(url)
    }

    private func exists(_ f: UploadFile) -> Bool { FileManager.default.fileExists(atPath: f.url.deletingLastPathComponent().path) }

    private func until(_ ok: () -> Bool) async {
        for _ in 0..<400 where !ok() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(ok())
    }
}

/// Tokens and the list of PCs move to where the share extension finds them, and no pairing is lost on the way
@MainActor
@Suite(.serialized)
struct MigrationTests {
    let service = "com.starkllm.app.tests.\(UUID().uuidString)"
    /// an earlier version: no group named, so the app's own
    var earlier: KeychainVault { KeychainVault(service: service) }
    var now: KeychainVault { KeychainVault(service: service, group: AppGroup.keychainGroup) }

    @Test func aTokenIsMovedIntoTheSharedGroup() throws {
        let shared = try #require(AppGroup.keychainGroup)
        defer { now.removeToken(for: "pc") }
        try earlier.setToken("T", for: "pc")
        #expect(now.items().map(\.group) != [shared], "what names no group stays the app's own")
        #expect(now.token(for: "pc") == "T", "found before it is moved")
        now.migrate()
        #expect(now.items().map(\.group) == [shared] && now.token(for: "pc") == "T")
        now.migrate()
        #expect(now.items().map(\.group) == [shared])
        try now.setToken("U", for: "pc")
        #expect(now.items().map(\.group) == [shared] && now.token(for: "pc") == "U")
    }

    @Test func aTokenKeepsItsProtection() throws {
        defer { now.removeToken(for: "pc") }
        try earlier.setToken("T", for: "pc")
        now.migrate()
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecReturnAttributes as String: true]
        var out: CFTypeRef?
        #expect(SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess)
        let kept = (out as? [String: Any])?[kSecAttrAccessible as String] as? String
        #expect(kept == kSecAttrAccessibleWhenUnlockedThisDeviceOnly as String)
    }

    @Test func aCopyThatFailsKeepsTheToken() throws {
        defer { now.removeToken(for: "pc") }
        try earlier.setToken("T", for: "pc")
        let before = now.items().map(\.group)
        KeychainVault(service: service, group: "not.ours").migrate()
        #expect(now.items().map(\.group) == before && now.token(for: "pc") == "T")
    }

    @Test func aCopyThatIsNotReadBackKeepsTheTokenAndIsRepeated() throws {
        defer { now.removeToken(for: "pc") }
        try earlier.setToken("T", for: "pc")
        now.migrate { _ in nil }
        #expect(now.items().count == 2, "interrupted after the copy")
        now.migrate()
        let shared = try #require(AppGroup.keychainGroup)
        #expect(now.items().map(\.group) == [shared] && now.token(for: "pc") == "T")
    }

    @Test func anEarlierVersionThatPairedAgainHasTheNewerToken() throws {
        let shared = try #require(AppGroup.keychainGroup)
        defer { now.removeToken(for: "pc") }
        try now.setToken("old", for: "pc")
        try addToOwn("new", for: "pc")      // the earlier version does not see the shared one
        #expect(now.items().count == 2)
        now.migrate()
        #expect(now.items().map(\.group) == [shared] && now.token(for: "pc") == "new")
    }

    @Test func theListIsMovedAndProtected() throws {
        let own = dir(), group = dir(), vault = MemoryVault()
        try LinkStore(directory: own, vault: vault).save(pc("a"), token: "T")
        #expect(LinkStore.migrated(from: own, to: group) == group)
        #expect(!FileManager.default.fileExists(atPath: list(own).path))
        #expect(LinkStore(directory: group, vault: vault).current == pc("a"))
        #expect(try list(group).resourceValues(forKeys: [.isExcludedFromBackupKey]).isExcludedFromBackup == true)
        #expect(LinkStore.migrated(from: own, to: group) == group, "nothing left to do")
        #expect(LinkStore(directory: group, vault: vault).current == pc("a"))
    }

    @Test func aListThatCannotBeWrittenStays() throws {
        let own = dir(), vault = MemoryVault()
        try LinkStore(directory: own, vault: vault).save(pc("a"), token: "T")
        let blocked = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try Data().write(to: blocked)
        #expect(LinkStore.migrated(from: own, to: blocked) == own)
        #expect(LinkStore(directory: own, vault: vault).current == pc("a"))
    }

    @Test func aListThatCannotBeReadIsNotRemoved() throws {
        let own = dir(), group = dir()
        try FileManager.default.createDirectory(at: own, withIntermediateDirectories: true)
        try Data("x".utf8).write(to: list(own))
        #expect(LinkStore.migrated(from: own, to: group) == own)
        #expect(FileManager.default.fileExists(atPath: list(own).path) && !FileManager.default.fileExists(atPath: list(group).path))
    }

    @Test func anInterruptedMoveIsRepeated() throws {
        let own = dir(), group = dir(), vault = MemoryVault()
        try LinkStore(directory: own, vault: vault).save(pc("a"), token: "T")
        try FileManager.default.createDirectory(at: group, withIntermediateDirectories: true)
        try FileManager.default.copyItem(at: list(own), to: list(group))
        #expect(LinkStore.migrated(from: own, to: group) == group)
        #expect(!FileManager.default.fileExists(atPath: list(own).path))
        #expect(LinkStore(directory: group, vault: vault).all == [pc("a")])
    }

    @Test func afterADowngradeBothListsCount() throws {
        let own = dir(), group = dir(), vault = MemoryVault()
        let before = LinkStore(directory: group, vault: vault)
        try before.save(pc("a"), token: "T")
        try before.save(pc("b"), token: "T")
        var again = pc("b")
        again.deviceID = "new"
        // the earlier version starts without a list and pairs one PC again and a new one
        let earlier = LinkStore(directory: own, vault: vault)
        try earlier.save(again, token: "U")
        try earlier.save(pc("c"), token: "V")
        #expect(LinkStore.migrated(from: own, to: group) == group)
        let after = LinkStore(directory: group, vault: vault)
        #expect(after.all == [pc("a"), again, pc("c")] && after.current == pc("c"))
    }

    private func addToOwn(_ token: String, for pcID: String) throws {
        let own = try #require(try ownGroup())
        let q: [String: Any] = [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: service,
                                kSecAttrAccount as String: pcID, kSecValueData as String: Data(token.utf8),
                                kSecAttrAccessGroup as String: own,
                                kSecAttrAccessible as String: kSecAttrAccessibleWhenUnlockedThisDeviceOnly]
        #expect(SecItemAdd(q as CFDictionary, nil) == errSecSuccess)
    }

    /// the group of an item that names none
    private func ownGroup() throws -> String? {
        let probe = KeychainVault(service: service + ".probe")
        try probe.setToken("x", for: "x")
        defer { probe.removeToken(for: "x") }
        return probe.items().first?.group
    }

    private func pc(_ id: String) -> PairedPC { PairedPC(pcName: id, addresses: ["10.0.0.1"], port: 1, fingerprint: id, deviceID: "d") }
    private func dir() -> URL { FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString) }
    private func list(_ d: URL) -> URL { d.appendingPathComponent(LinkStore.fileName) }
}
