import SwiftUI
import UIKit

/// Puts the lock over everything, also over sheets, alerts and the camera: a window of its own above them. It follows
/// the scene's own notifications, so the cover is there before iOS takes the picture for the app switcher.
struct LockWindow: UIViewRepresentable {
    let lock: AppLock

    func makeUIView(context: Context) -> LockAnchor { LockAnchor(lock: lock) }
    func updateUIView(_ view: LockAnchor, context: Context) { view.show(lock.hides) }
}

final class LockAnchor: UIView {
    private let lock: AppLock
    private var cover: UIWindow?
    private var observers: [NSObjectProtocol] = []

    init(lock: AppLock) {
        self.lock = lock
        super.init(frame: .zero)
        isUserInteractionEnabled = false
    }

    @available(*, unavailable) required init?(coder: NSCoder) { fatalError() }

    override func didMoveToWindow() {
        super.didMoveToWindow()
        observers.forEach(NotificationCenter.default.removeObserver)
        observers = []
        guard let scene = window?.windowScene else {
            cover = nil
            return
        }
        on(UIScene.willDeactivateNotification, scene) { $0.lock.willLeave() }
        on(UIScene.didEnterBackgroundNotification, scene) { $0.lock.left() }
        on(UIScene.didActivateNotification, scene) {
            $0.lock.cameBack()
            $0.askByItself()
        }
        show(lock.hides)
        if scene.activationState == .foregroundActive { askByItself() }
    }

    private func askByItself() {
        Task { await lock.unlockByItself() }
    }

    private func on(_ name: Notification.Name, _ scene: UIWindowScene, _ change: @escaping @MainActor (LockAnchor) -> Void) {
        observers.append(NotificationCenter.default.addObserver(forName: name, object: scene, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self else { return }
                change(self)
                self.show(self.lock.hides)
            }
        })
    }

    func show(_ hides: Bool) {
        guard let scene = window?.windowScene else { return }
        if hides, cover == nil {
            window?.endEditing(true)
            let w = UIWindow(windowScene: scene)
            w.windowLevel = .alert + 1
            w.rootViewController = UIHostingController(rootView: LockScreen(lock: lock).themed(.current))
            w.accessibilityViewIsModal = true
            w.isHidden = false
            cover = w
        } else if !hides, let w = cover {
            w.isHidden = true
            cover = nil
        }
    }
}

/// The cover: the logo alone in the app switcher, with "Unlock" when the app is locked
struct LockScreen: View {
    @Environment(\.appTheme) private var theme
    let lock: AppLock

    var body: some View {
        ZStack {
            ThemeBackground(theme: theme)
            GeometryReader { space in ScrollView { VStack(spacing: 20) {
                Brand.logo.resizable().scaledToFit().frame(width: 96, height: 96).accessibilityHidden(true)
                if lock.locked {
                    Text("lock_title").font(.title2.bold()).multilineTextAlignment(.center).accessibilityAddTraits(.isHeader)
                    if !lock.available {
                        Text("app_lock_unavailable_ios").foregroundStyle(Brand.quiet).multilineTextAlignment(.center)
                    }
                    Button { Task { await lock.unlock() } } label: {
                        Label("unlock", systemImage: "lock.open").padding(.horizontal, 12)
                    }
                    .buttonStyle(.borderedProminent).tint(theme.fill)
                    .controlSize(.large)
                    .disabled(lock.asking || !lock.available)
                }
            }
            .padding(24)
            .frame(maxWidth: .infinity, minHeight: space.size.height)
            }
            .scrollBounceBehavior(.basedOnSize) }
        }
    }
}
