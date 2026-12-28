import CoreGraphics
import Foundation
import StarkCore
import SwiftUI
import Testing
@testable import StarkLLM

/// Pairing as far as the Simulator can go: QR codes made in the test and read from a picture (the live camera waits
/// for the test on a real device), the paired PCs with their tokens in the Keychain, and the pairing flow against a
/// stand-in for the PC.
@MainActor
struct PairingTests {
    let fp = String(repeating: "A", count: 43)
    var code: String {
        "starkllm://pair?v=1&n=GEEKOM+PC&a=192.168.0.47%2C10.0.0.5&p=47615&f=\(fp)&c=\(String(repeating: "B", count: 22))"
            + "&r=wss%3A%2F%2Frelay.starkllm.com&i=\(String(repeating: "C", count: 22))"
    }

    @Test func aQrCodeOfThePcIsReadFromAPicture() throws {
        let image = try #require(QRCode.image(of: code))
        let texts = try QRCode.texts(in: image)
        #expect(texts == [code])
        let first = try #require(texts.first)
        let info = try #require(PairingInfo.parse(first))
        #expect(info.pcName == "GEEKOM PC" && info.port == 47615 && info.relayURL == "wss://relay.starkllm.com")
    }

    @Test func aLargePictureIsMadeSmallerAndStillRead() throws {
        let small = try #require(QRCode.image(of: code))
        let data = try #require(UIImage(cgImage: small).pngData())
        let picture = try #require(QRCode.picture(data, maxPixels: 400))
        #expect(max(picture.width, picture.height) <= 400 && max(small.width, small.height) > 400)
        #expect(try QRCode.texts(in: picture) == [code])
        #expect(QRCode.picture(Data("no picture".utf8)) == nil)
    }

    @Test func anotherQrCodeIsNotTaken() throws {
        let model = PairingModel(store: store(), service: FakeService(), deviceName: "iPhone")
        let image = try #require(QRCode.image(of: "https://www.starkllm.com/"))
        let text = try #require(try QRCode.texts(in: image).first)
        model.scanned(text)
        #expect(model.state == .failed(String(localized: "not_a_starkllm_code")))
    }

    @Test func pairingAsksFirstThenKeepsTheTokenInTheVault() async throws {
        let vault = MemoryVault()
        let links = store(vault: vault)
        let service = FakeService()
        let model = PairingModel(store: links, service: service, deviceName: "iPhone von Anna")
        model.scanned(code)
        guard case .confirm(let info) = model.state else { Issue.record("no confirmation: \(model.state)"); return }
        #expect(info.pcName == "GEEKOM PC")
        #expect(service.paired.isEmpty, "nothing is sent before the user confirms")
        await model.confirm()
        #expect(model.state == .paired(pcName: "GEEKOM", version: "2.7.0"))
        #expect(service.paired == ["iPhone von Anna"])
        let pc = try #require(links.current)
        #expect(pc.deviceID == "d1" && pc.addresses == ["192.168.0.47", "10.0.0.5"] && pc.relayID == String(repeating: "C", count: 22))
        #expect(links.token(for: pc) == "TOKEN-1")
        // the token is not in the file, only in the vault
        let file = try String(contentsOf: links.fileForTesting, encoding: .utf8)
        #expect(!file.contains("TOKEN-1"))

        // the same PC again: the PC is told which pairing this replaces
        let again = PairingModel(store: links, service: service, deviceName: "iPhone von Anna")
        again.scanned(code)
        await again.confirm()
        #expect(service.replaced == ["d1"])
        #expect(links.all.count == 1)

        try links.remove(pc.id)
        #expect(links.all.isEmpty && vault.count == 0)
    }

    @Test func thePairingScreenStaysWhileThePcIsAsked() async throws {
        let service = FakeService()
        service.hold = true
        let model = PairingModel(store: store(), service: service, deviceName: "iPhone")
        model.scanned(code)
        #expect(!model.isPairing)
        let work = Task { await model.confirm() }
        for _ in 0..<200 where !model.isPairing { try await Task.sleep(for: .milliseconds(5)) }
        #expect(model.isPairing && !model.isPaired)
        service.hold = false
        await work.value
        #expect(model.isPaired && !model.isPairing)
    }

    @Test func theCodeOfThePcIsShownAndCancelGoesBackToTheScanner() async throws {
        let service = FakeService()
        service.hold = true
        let links = store()
        let model = PairingModel(store: links, service: service, deviceName: "iPhone")
        model.scanned(code)
        let work = Task { await model.confirm() }
        for _ in 0..<400 where service.nonces.isEmpty { try await Task.sleep(for: .milliseconds(5)) }
        guard case .pairing(let info, let match) = model.state else { Issue.record("not waiting: \(model.state)"); return }
        let nonce = try #require(service.nonces.first)
        #expect(match == PairMatch.code(pairingCode: info.code, fingerprint: info.fingerprint, nonce: nonce) && match.count == 6)
        model.cancel()
        await work.value
        #expect(model.state == .idle && links.all.isEmpty && service.paired.isEmpty)

        // the same QR code again: another code, and it can be allowed
        service.hold = false
        model.scanned(code)
        await model.confirm()
        #expect(model.isPaired && Set(service.nonces).count == 2)
    }

    @Test func whatThePersonAtThePcDecidedIsSaid() async {
        for (problem, key) in [(Problem.pairingRefused, "error_pair_refused_ios"), (.pairingTimeout, "error_pair_timeout"),
                               (.pairingBusy, "error_pair_busy_ios")] {
            let model = PairingModel(store: store(), service: FakeService(fail: problem), deviceName: "iPhone")
            model.scanned(code)
            await model.confirm()
            let text = Bundle.main.localizedString(forKey: key, value: nil, table: nil)
            #expect(text != key && model.state == .failed(text))
        }
    }

    /// swiped down or closed at the top, not with the button under the result
    @Test func thePcIsUsedHoweverTheScreenIsClosed() async throws {
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        let root = UIViewController()
        window.rootViewController = root
        window.isHidden = false
        defer { window.isHidden = true }
        for pairs in [true, false] {
            let model = PairingModel(store: store(), service: FakeService(), deviceName: "iPhone")
            var told = 0
            let sheet = UIHostingController(rootView: PairingView(model: model) { told += 1 })
            root.present(sheet, animated: false)
            model.scanned(code)
            if pairs { await model.confirm() }
            try await Task.sleep(for: .milliseconds(200))
            #expect(told == 0)
            await withCheckedContinuation { done in root.dismiss(animated: false) { done.resume() } }
            try await Task.sleep(for: .milliseconds(200))
            #expect(told == (pairs ? 1 : 0))
        }
    }

    @Test func theProblemIsShownInWords() async throws {
        let model = PairingModel(store: store(), service: FakeService(fail: .codeClosed), deviceName: "iPhone")
        model.scanned(code)
        await model.confirm()
        #expect(model.state == .failed(String(localized: "error_code_closed")))
        #expect(PairingModel.text(for: .wrongPC) == String(localized: "error_wrong_pc_ios"))
    }

    @Test func aDeniedCameraIsNotABlackScanner() {
        #expect(CameraAccess.of(.denied, hasCamera: true) == .denied && CameraAccess.of(.restricted, hasCamera: true) == .denied)
        #expect(CameraAccess.of(.denied, hasCamera: false) == .denied, "iOS may hide the camera from an app that may not use it")
        #expect(CameraAccess.of(.notDetermined, hasCamera: true) == .ask && CameraAccess.of(.authorized, hasCamera: true) == .allowed)
        #expect(CameraAccess.of(.notDetermined, hasCamera: false) == .none && CameraAccess.of(.authorized, hasCamera: false) == .none)
    }

    @Test func theKeychainKeepsTokensPerPc() throws {
        let vault = KeychainVault(service: "com.starkllm.app.tests.\(UUID().uuidString)")
        try vault.setToken("one", for: "pc1")
        try vault.setToken("two", for: "pc1")
        #expect(vault.token(for: "pc1") == "two")
        #expect(vault.token(for: "pc2") == nil)
        vault.removeToken(for: "pc1")
        #expect(vault.token(for: "pc1") == nil)
    }

    /// a PC with another certificate than at the first pairing is still the same PC: everything is stored under its id
    @Test func theLinkIdStaysWhenTheCertificateChanges() async throws {
        let first = String(repeating: "C", count: 43)
        let vault = MemoryVault(), links = store(vault: vault)
        try links.save(PairedPC(pcName: "PC", addresses: ["10.0.0.5"], port: 1, fingerprint: first, deviceID: "d0"), token: "T")
        var pc = try #require(links.current)
        #expect(pc.id == first && pc.linkID == nil)
        // the PC announces its next certificate, then a hello comes over it
        #expect(links.keepPins(for: first, helloOver: first, announcing: fp) == LinkPins(pin: first, nextPin: fp))
        #expect(links.current?.nextFingerprint == fp && links.current?.id == first)
        #expect(links.keepPins(for: first, helloOver: fp, announcing: nil) == LinkPins(pin: fp))
        pc = try #require(links.current)
        #expect(pc.id == first && pc.fingerprint == fp && pc.nextFingerprint == nil && links.token(for: pc) == "T")
        #expect(links.keepPins(for: first, helloOver: first, announcing: nil) == LinkPins(pin: fp), "a late answer over the old one")
        #expect(links.keepPins(for: "other", helloOver: first, announcing: nil) == nil)

        // paired again with the code of the new certificate: one PC, under the same id, and the PC is told which it replaces
        let service = FakeService()
        let model = PairingModel(store: links, service: service, deviceName: "iPhone")
        model.scanned(code)
        await model.confirm()
        #expect(model.isPaired && service.replaced == ["d0"])
        #expect(links.all.count == 1 && links.current?.id == first && links.current?.fingerprint == fp)
        #expect(links.current.flatMap(links.token(for:)) == "TOKEN-1" && vault.count == 1)
    }

    /// paired again while the next certificate is announced: the code may already carry that one
    @Test func theCodeOfTheNextCertificateIsTheSamePc() async throws {
        let first = String(repeating: "C", count: 43)
        let links = store(), service = FakeService()
        try links.save(PairedPC(pcName: "PC", addresses: ["10.0.0.5"], port: 1, fingerprint: first, deviceID: "d0",
                                nextFingerprint: fp), token: "T")
        let model = PairingModel(store: links, service: service, deviceName: "iPhone")
        model.scanned(code)
        await model.confirm()
        #expect(service.replaced == ["d0"] && links.all.count == 1)
        #expect(links.current?.id == first && links.current?.pins == LinkPins(pin: fp))
    }

    /// what the app stored before there was a link id
    @Test func aPairingOfAnEarlierVersionKeepsItsId() throws {
        let json = #"{"pcName":"PC","addresses":["10.0.0.5"],"port":1,"fingerprint":"\#(fp)","deviceID":"d"}"#
        let pc = try JSONDecoder().decode(PairedPC.self, from: Data(json.utf8))
        #expect(pc.id == fp && pc.linkID == nil)
        #expect(try !String(decoding: JSONEncoder().encode(pc), as: UTF8.self).contains("linkID"))
    }

    @Test func theAddressThatAnsweredGoesFirst() throws {
        let links = store()
        try links.save(PairedPC(pcName: "PC", addresses: ["192.168.0.47", "10.0.0.5"], port: 1, fingerprint: fp, deviceID: "d"),
                       token: "T")
        try links.preferAddress("10.0.0.5", for: fp)
        #expect(links.current?.addresses == ["10.0.0.5", "192.168.0.47"])
        try links.preferAddress("8.8.8.8", for: fp)       // not one of the PC's addresses: ignored
        #expect(links.current?.addresses == ["10.0.0.5", "192.168.0.47"])
    }

    @Test func anotherIdAtTheRelayIsKeptForThatPcOnly() throws {
        let links = store()
        let a = String(repeating: "A", count: 22), b = String(repeating: "B", count: 22), other = String(repeating: "C", count: 43)
        let relay = "wss://relay.starkllm.com"
        try links.save(PairedPC(pcName: "Home", addresses: ["10.0.0.5"], port: 1, fingerprint: other, deviceID: "d",
                                relayURL: relay, relayID: a), token: "T")
        try links.save(PairedPC(pcName: "PC", addresses: ["10.0.0.6"], port: 1, fingerprint: fp, deviceID: "d",
                                relayURL: relay, relayID: a), token: "T")
        try links.setRelayIDs(try #require(RelayIDs(current: b, earlier: a)), for: fp)
        #expect(links.current?.relayID == b && links.current?.earlierRelayID == a)
        #expect(links.current.flatMap(links.token(for:)) == "T", "no new pairing")
        let home = try #require(links.all.first { $0.id == other })
        #expect(home.relayID == a && home.earlierRelayID == nil)

        // pairing again takes what the code says
        try links.save(PairedPC(pcName: "PC", addresses: ["10.0.0.6"], port: 1, fingerprint: fp, deviceID: "d2",
                                relayURL: relay, relayID: b), token: "T2")
        #expect(links.current?.relayID == b && links.current?.earlierRelayID == nil)

        // a pairing with a relay keeps its address
        try links.setRelayIDs(try #require(RelayIDs(current: a)), url: "wss://other.example.com", for: fp)
        #expect(links.current?.relayURL == relay && links.current?.relayID == a)

        // a pairing without the relay stays without, until the PC names the address too
        try links.save(PairedPC(pcName: "PC", addresses: ["10.0.0.6"], port: 1, fingerprint: fp, deviceID: "d3"), token: "T3")
        try links.setRelayIDs(try #require(RelayIDs(current: b)), for: fp)
        #expect(links.current?.relayID == nil)
        try links.setRelayIDs(try #require(RelayIDs(current: b)), url: relay, for: fp)
        #expect(links.current?.relayURL == relay && links.current?.relayID == b && links.current?.earlierRelayID == nil)
        #expect(links.current.flatMap(links.token(for:)) == "T3" && links.all.count == 2, "no new pairing")
    }

    @Test func aPairingOfAnEarlierVersionIsRead() throws {
        let old = #"{"pcName":"PC","addresses":["10.0.0.5"],"port":1,"fingerprint":"F","deviceID":"d","relayURL":"wss://relay.starkllm.com","relayID":"R"}"#
        let pc = try JSONDecoder().decode(PairedPC.self, from: Data(old.utf8))
        #expect(pc.relayID == "R" && pc.earlierRelayID == nil)
    }

    private func store(vault: TokenVault = MemoryVault()) -> LinkStore {
        LinkStore(directory: FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString), vault: vault)
    }
}

final class FakeService: PairingService, @unchecked Sendable {
    private let lock = NSLock()
    private var _paired: [String] = []
    private var _replaced: [String] = []
    private var _nonces: [String] = []
    let fail: Problem?
    private var _hold = false
    /// the PC takes its time
    var hold: Bool {
        get { lock.withLock { _hold } }
        set { lock.withLock { _hold = newValue } }
    }

    init(fail: Problem? = nil) { self.fail = fail }

    var paired: [String] { lock.withLock { _paired } }
    var replaced: [String] { lock.withLock { _replaced } }
    var nonces: [String] { lock.withLock { _nonces } }

    func pair(_ info: PairingInfo, deviceName: String, nonce: String, earlier: PairedPC?, earlierToken: String?) async throws -> PairResponse {
        lock.withLock { _nonces.append(nonce) }
        while hold { try await Task.sleep(for: .milliseconds(5)) }
        if let fail { throw APIError(fail) }
        lock.withLock {
            _paired.append(deviceName)
            if let earlier { _replaced.append(earlier.deviceID) }
        }
        let json = #"{"device_id":"d1","token":"TOKEN-1","pc_name":"GEEKOM","version":"2.7.0"}"#
        return try JSONDecoder().decode(PairResponse.self, from: Data(json.utf8))
    }

    func hello(_ pc: PairedPC, token: String) async throws -> Hello { Hello(pcName: "GEEKOM", version: "2.7.0") }
}
