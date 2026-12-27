import Foundation
import StarkCore
import Testing
import UIKit
import UniformTypeIdentifiers
@testable import StarkLLM

/// Files and photos on their way to the PC
@MainActor
@Suite(.serialized)
struct UploadTests {
    let letters = Workspace(id: 1, name: "Letters")

    @Test func aFileIsSentReadByThePcAndDeletedHere() async throws {
        let service = FakeChat()
        service.statuses = ["extracting", "embedding", "indexed"]
        let pc = model(service)
        let file = try UploadFile.from(try source("brief.pdf", Data("%PDF".utf8)))
        let upload = UploadModel(name: file.name, workspace: letters)
        #expect(FileManager.default.fileExists(atPath: file.url.path))
        upload.start(file, pc: pc, poll: .milliseconds(5))
        #expect(upload.announcement == nil, "nothing while it is sent")
        await until { upload.phase == .ready }
        #expect(upload.announcement == String(localized: "upload_ready"))
        #expect(service.uploaded == ["1 brief.pdf application/pdf"])
        #expect(service.statusCalls == 3)
        #expect(!FileManager.default.fileExists(atPath: file.url.path))
        #expect(upload.text == String(localized: "upload_ready"))
    }

    @Test func aFileThePcCannotRead() async throws {
        let service = FakeChat()
        service.statuses = ["failed"]
        let upload = UploadModel(name: "a.pdf", workspace: letters)
        upload.start(try UploadFile.from(try source("a.pdf", Data([1]))), pc: model(service), poll: .milliseconds(5))
        await until { upload.phase == .failed(String(localized: "upload_unreadable")) }
    }

    @Test func thePcsReasonIsShown() async throws {
        let service = FakeChat()
        for (code, helps, key) in [("index_model_mismatch", true, "upload_reason_reindex"), ("password_protected", false, "upload_reason_password"),
                                   ("a-new-code", false, "upload_unreadable"), ("a-new-code", true, "upload_reason_reindex"),
                                   ("unknown", false, "upload_unreadable")] {
            (service.statuses, service.uploadReason, service.reindexHelps) = (["embedding", "failed"], code, helps)
            let upload = UploadModel(name: "a.pdf", workspace: letters)
            upload.start(try UploadFile.from(try source("a.pdf", Data([1]))), pc: model(service), poll: .milliseconds(5))
            await until { upload.phase == .failed(String(localized: String.LocalizationValue(key))) }
        }
        (service.uploadFails, service.uploadReason) = (.server, "disk_full")
        let pc = model(service)
        let file = try UploadFile.from(try source("a.pdf", Data([1])))
        let upload = UploadModel(name: "a.pdf", workspace: letters)
        upload.start(file, pc: pc)
        await until { upload.phase == .failed(String(localized: "upload_reason_disk_full")) }
        #expect(pc.notice == nil && !FileManager.default.fileExists(atPath: file.url.path))
    }

    @Test func everyCodeHasItsText() {
        for code in ["unsupported_type", "too_large", "empty_file", "disk_full", "save_failed", "index_model_mismatch", "no_text",
                     "damaged_file", "password_protected", "embedding_unavailable"] {
            #expect(UploadReason.text(code)?.hasPrefix("upload_") == false, "\(code)")
        }
        #expect(UploadReason.text(nil) == nil && UploadReason.text("unknown") == nil && UploadReason.text("missing") == nil)
    }

    @Test func aRefusedUploadSaysWhyAndLeavesNothing() async throws {
        let service = FakeChat()
        service.uploadFails = .notAllowed
        let pc = model(service)
        let file = try UploadFile.from(try source("a.txt", Data([1])))
        let upload = UploadModel(name: "a.txt", workspace: letters)
        upload.start(file, pc: pc)
        await until { upload.phase == .failed(String(localized: "error_not_allowed_ios")) }
        #expect(pc.notice == nil && !FileManager.default.fileExists(atPath: file.url.path))
    }

    @Test func aCutUploadIsSentAgainWithTheSameFile() async throws {
        let service = FakeChat()
        service.uploadFails = .unreachable
        let pc = model(service)
        let file = try UploadFile.from(try source("a.txt", Data([1])))
        let upload = UploadModel(name: "a.txt", workspace: letters)
        upload.start(file, pc: pc, poll: .milliseconds(5))
        // the PC answers again: not "cannot be reached"
        await until { upload.phase == .cut(String(localized: "upload_cut")) }
        #expect(pc.hello?.signedIn == true && pc.notice == nil && !upload.isSending)
        #expect(FileManager.default.fileExists(atPath: file.url.path))
        service.uploadFails = nil
        upload.sendAgain(pc: pc, poll: .milliseconds(5))
        upload.sendAgain(pc: pc)       // a second tap does nothing
        await until { upload.phase == .ready }
        #expect(service.uploaded.count == 2 && !FileManager.default.fileExists(atPath: file.url.path))
    }

    @Test func aCutUploadSaysThatThePcIsAwayAndClosingDeletesTheFile() async throws {
        let service = FakeChat()
        service.uploadFails = .unreachable
        service.helloFails = .unreachable
        let pc = model(service)
        let file = try UploadFile.from(try source("a.txt", Data([1])))
        let upload = UploadModel(name: "a.txt", workspace: letters)
        upload.start(file, pc: pc)
        await until { upload.phase == .cut(PairingModel.text(for: .unreachable)) }
        #expect(pc.hello == nil && pc.notice == nil && FileManager.default.fileExists(atPath: file.url.path))
        upload.cancel()
        #expect(!FileManager.default.fileExists(atPath: file.url.path))
        upload.sendAgain(pc: pc)
        #expect(service.uploaded.count == 1)
    }

    @Test func cancelStopsAndLeavesNothing() async throws {
        let service = FakeChat()
        service.uploadHangs = true
        let file = try UploadFile.from(try source("a.txt", Data([1])))
        let upload = UploadModel(name: "a.txt", workspace: letters)
        upload.start(file, pc: model(service))
        await until { service.uploaded.count == 1 && upload.phase == .sending(0.5) }
        upload.cancel()
        await until { !FileManager.default.fileExists(atPath: file.url.path) }
        #expect(upload.isSending && service.statusCalls == 0)
    }

    @Test func oneUploadAtATime() async throws {
        let service = FakeChat()
        service.uploadHangs = true
        let pc = model(service)
        let second = try UploadFile.from(try source("b.txt", Data([1])))
        pc.send(try UploadFile.from(try source("a.txt", Data([1]))), to: letters)
        pc.send(second, to: letters)
        #expect(pc.upload?.name == "a.txt" && !FileManager.default.fileExists(atPath: second.url.path))
        pc.upload?.cancel()
    }

    @Test func aFullDeviceIsSaid() {
        let posix = NSError(domain: NSPOSIXErrorDomain, code: Int(ENOSPC))
        #expect(UploadFile.Refused.of(posix) == .noSpace)
        #expect(UploadFile.Refused.of(CocoaError(.fileWriteOutOfSpace)) == .noSpace)
        #expect(UploadFile.Refused.of(NSError(domain: NSCocoaErrorDomain, code: 512, userInfo: [NSUnderlyingErrorKey: posix])) == .noSpace)
        #expect(UploadFile.Refused.of(CocoaError(.fileReadNoSuchFile)) == .unreadable && UploadFile.Refused.of(nil) == .unreadable)
        #expect(UploadFile.Refused.of(UploadFile.Refused.tooLarge) == .tooLarge)
        #expect(UploadModel(refused: .noSpace, workspace: letters).phase == .failed(String(localized: "upload_no_space")))
    }

    @Test func onlyWhatThePcTakes() throws {
        #expect(throws: UploadFile.Refused.unreadable) { _ = try UploadFile.from(try source("a.exe", Data([1]))) }
        #expect(throws: UploadFile.Refused.unreadable) { _ = try UploadFile.from(try source("empty.pdf", Data())) }
        let big = try source("big.pdf", Data([1]))
        let handle = try FileHandle(forWritingTo: big)
        try handle.truncate(atOffset: UInt64(UploadFile.maxSize + 1))
        try handle.close()
        #expect(throws: UploadFile.Refused.tooLarge) { _ = try UploadFile.from(big) }
        #expect(throws: UploadFile.Refused.unreadable) { _ = try UploadFile.from(imageData: Data("no image".utf8)) }
    }

    @Test func photosBecomeAFormatThePcReads() throws {
        let image = UIGraphicsImageRenderer(size: CGSize(width: 20, height: 10)).image { $0.fill(CGRect(x: 0, y: 0, width: 20, height: 10)) }
        let camera = try UploadFile.from(image: image)
        #expect(camera.name.hasSuffix(".jpg") && camera.mimeType == "image/jpeg")
        #expect(camera.name.unicodeScalars.allSatisfy { $0 != "\u{200F}" })
        let png = try UploadFile.from(imageData: try #require(image.pngData()))
        #expect(png.name.hasSuffix(".png"))
        if let heic = image.heicData() {
            let file = try UploadFile.from(try source("IMG_1.HEIC", heic))
            #expect(file.name == "IMG_1.jpg" && file.mimeType == "image/jpeg")
            #expect(try Data(contentsOf: file.url).starts(with: [0xFF, 0xD8]))
        }
        UploadFile.clear()
        #expect(!FileManager.default.fileExists(atPath: camera.url.path))
    }

    private func source(_ name: String, _ data: Data) throws -> URL {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let url = folder.appendingPathComponent(name)
        try data.write(to: url)
        return url
    }

    private func model(_ service: FakeChat) -> PCModel {
        PCModel(pc: PairedPC(pcName: "PC", addresses: [], port: 1, fingerprint: "f", deviceID: "d"), service: service,
                prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }

    private func until(_ done: () -> Bool) async {
        for _ in 0..<300 where !done() { try? await Task.sleep(for: .milliseconds(10)) }
        #expect(done())
    }
}
