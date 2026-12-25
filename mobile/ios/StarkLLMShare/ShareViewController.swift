import StarkCore
import StarkLink
import SwiftUI
import UIKit
import UniformTypeIdentifiers

/// The share sheet's entry: one file or photo to the paired PC, or a passage of text for a question about it
@objc(ShareViewController)
final class ShareViewController: UIViewController {
    private var model: ShareModel?
    /// as long as the sheet is open
    private var copies: ShareCopies?

    override func viewDidLoad() {
        super.viewDidLoad()
        copies = ShareCopies()
        let store = LinkStore.shared()
        let pc = store?.current
        // the file among what was shared: Safari puts the page's address beside a PDF
        let provider = ((extensionContext?.inputItems as? [NSExtensionItem])?.flatMap { $0.attachments ?? [] } ?? [])
            .first { ProviderBox.fileType(of: $0) != nil }
        let box = ProviderBox(copies == nil ? nil : provider)
        var name = pc?.pcName ?? ""
        var service: ChatService? = pc.flatMap { store?.link(to: $0, readsOnly: true, onRoute: { _ in }) }
        // the demo (sample data): the file goes nowhere
        if AppGroup.defaults?.bool(forKey: DemoChatService.key) == true { (name, service) = (DemoChatService.pc.pcName, DemoChatService()) }
        let model = ShareModel(pcName: name, service: service, lockIsOn: AppGroup.lockIsOn(), text: { await box.text() }) { await box.file() }
        self.model = model
        let theme = AppTheme.doodleNight
        // the theme's own light or dark does not reach a sheet that another app shows: its text was black on dark
        overrideUserInterfaceStyle = theme.light ? .light : .dark
        let host = UIHostingController(rootView: ShareView(model: model) { [weak self] in self?.close() }.themed(theme))
        addChild(host)
        host.view.frame = view.bounds
        host.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(host.view)
        host.didMove(toParent: self)
        // a swipe must not end a file on its way
        isModalInPresentation = true
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        model?.cancel()
    }

    private func close() {
        model?.cancel()
        extensionContext?.completeRequest(returningItems: nil)
    }
}

/// The shared file: the app's own copy of it, made while the other app's is there
private struct ProviderBox: @unchecked Sendable {
    let provider: NSItemProvider?
    init(_ provider: NSItemProvider?) { self.provider = provider }

    /// the type the app can send, if the item has one (an address does not count, though it is text)
    static func fileType(of provider: NSItemProvider) -> String? {
        provider.registeredTypeIdentifiers.first { id in
            guard let t = UTType(id), !t.conforms(to: .url) else { return false }
            return UploadFile.types.contains { t.conforms(to: $0) }
        }
    }

    /// A passage marked in another app; nil for a text file, which is a document
    func text() async -> String? {
        guard let provider, let type = Self.fileType(of: provider), UTType(type)?.conforms(to: .plainText) == true,
              !provider.hasItemConformingToTypeIdentifier(UTType.fileURL.identifier), provider.suggestedName == nil else { return nil }
        let text: String? = await withCheckedContinuation { done in
            provider.loadItem(forTypeIdentifier: type) { item, _ in
                // a file comes as its address
                done.resume(returning: item as? String ?? (item as? Data).flatMap { String(data: $0, encoding: .utf8) })
            }
        }
        let passage = text?.trimmingCharacters(in: .whitespacesAndNewlines)
        return passage?.isEmpty == false ? passage : nil
    }

    func file() async -> Result<UploadFile, UploadFile.Refused> {
        guard let provider, let type = Self.fileType(of: provider) else { return .failure(.unreadable) }
        return await withCheckedContinuation { done in
            provider.loadFileRepresentation(forTypeIdentifier: type) { url, error in
                guard let url else { return done.resume(returning: .failure(.of(error))) }
                do {
                    // an extension has little memory: a photo that must be converted is made smaller first
                    done.resume(returning: .success(try UploadFile.from(url, maxPixels: 4096, protection: .complete)))
                } catch {
                    done.resume(returning: .failure(.of(error)))
                }
            }
        }
    }
}
