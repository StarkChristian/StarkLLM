import StarkCore
import SwiftUI
import Testing
@testable import StarkLLM

/// The smallest screen in landscape with the largest text
@MainActor @Suite(.serialized)
struct LowScreenTests {
    private let letters = Workspace(id: 1, name: "Letters")

    private func model() -> PCModel {
        PCModel(pc: DemoChatService.pc, service: DemoChatService(), prefs: UserDefaults(suiteName: UUID().uuidString)!)
    }

    /// The end of the chat is on the screen. (Scrolled to the line under the last message, the lazy stack showed nothing at
    /// all when the app itself runs right to left. The direction of a view alone does not do that, so this test finds it
    /// only with `-testLanguage fa`; CI runs it so too.)
    @Test func theEndOfAChatIsShown() async throws {
        let pc = model()
        let chat = pc.open(ChatSummary(id: 42, title: "Electricity bill"), in: letters)
        await chat.appear()
        let size = CGSize(width: 568, height: 320)
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.frame = CGRect(origin: .zero, size: size)
        defer { window.isHidden = true }
        let host = UIHostingController(rootView: NavigationStack { ChatView(model: chat, pc: pc) }
            .dynamicTypeSize(.accessibility5))
        host.traitOverrides.verticalSizeClass = .compact
        host.traitOverrides.preferredContentSizeCategory = .accessibilityExtraExtraExtraLarge
        host.additionalSafeAreaInsets = UIEdgeInsets(top: -scene.windows[0].safeAreaInsets.top, left: 59, bottom: -13, right: 59)
        window.overrideUserInterfaceStyle = .light
        window.rootViewController = host
        window.isHidden = false
        try await Task.sleep(for: .milliseconds(900))
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        let picture = UIGraphicsImageRenderer(bounds: window.bounds, format: format).image { _ in
            window.drawHierarchy(in: window.bounds, afterScreenUpdates: true)
        }
        // between the title and the question field
        let image = try #require(picture.cgImage?.cropping(to: CGRect(x: 60, y: 70, width: 448, height: 100)))
        var pixels = [UInt8](repeating: 0, count: image.width * image.height)
        try pixels.withUnsafeMutableBytes { buffer in
            let context = try #require(CGContext(data: buffer.baseAddress, width: image.width, height: image.height, bitsPerComponent: 8,
                                                 bytesPerRow: image.width, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue))
            context.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
        }
        #expect(pixels.count { $0 < 150 } > 200)
    }

    @Test func twoNoticesLeaveRoom() throws {
        let pc = model()
        func height(_ vertical: UserInterfaceSizeClass) -> CGFloat {
            let view = VStack(spacing: 8) { NoticeCard(pc: pc) }.frame(width: 426)
                .dynamicTypeSize(.accessibility5).environment(\.verticalSizeClass, vertical)
            return UIHostingController(rootView: view).sizeThatFits(in: CGSize(width: 426, height: 2000)).height
        }
        pc.notice = String(repeating: "The PC cannot be reached. ", count: 8)
        #expect(height(.compact) == 90 && height(.regular) == 170)
        pc.info = String(repeating: "Your question stays on this device. ", count: 6)
        // 320, without the title bar (54) and the question field (96 with its margins)
        #expect(height(.compact) <= 170, "\(height(.compact))")
    }
}
