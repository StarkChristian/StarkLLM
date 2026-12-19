import StarkCore
import SwiftUI

/// What lies over Home: one chat, the chats of a workspace, or one of the places in the side menu
enum AppRoute: Hashable {
    case chat(ChatModel)
    case workspace(Workspace)
    case deadlines, pc, settings
}

/// The one way around the app (chat page F, owner's decision of 14 December 2026; the tab bar is gone): the screens in
/// one stack with Home at its root, and the side menu. On a phone and a narrow window the menu slides in from the start
/// side (from the right in Arabic and Persian); from 840 points on it stands beside the screens. The stack keeps its
/// place in the view tree in both, so turning the device or resizing the window loses nothing.
struct AppShell<Side: View, Content: View>: View {
    /// the menu is open; without meaning while it stands beside the screens
    @Binding var open: Bool
    /// a swipe from the edge opens the menu only on Home: elsewhere it is the way back
    let atHome: Bool
    @ViewBuilder let menu: Side
    @ViewBuilder let content: Content
    @Environment(\.appTheme) private var theme
    @Environment(\.layoutDirection) private var direction
    @Environment(\.accessibilityReduceMotion) private var still

    var body: some View {
        GeometryReader { window in
            let beside = window.size.width >= Layout.menuBeside
            ZStack(alignment: .leading) {
                HStack(spacing: 0) {
                    if beside {
                        menu.frame(width: Layout.menuWidth).background(theme.card.ignoresSafeArea())
                        Divider().ignoresSafeArea()
                    }
                    content
                        .environment(\.openMenu, opener(beside: beside))
                        .frame(maxWidth: .infinity)
                        .accessibilityHidden(open && !beside)
                        .background(StackHidden(hidden: open && !beside))
                }
                if !beside {
                    if atHome, !open {
                        Color.clear.contentShape(.rect).frame(width: 14).ignoresSafeArea()
                            .gesture(DragGesture(minimumDistance: 12).onEnded { if along($0) > 40 { show(true) } })
                            .accessibilityHidden(true)
                    }
                    if open { modal(width: min(Layout.menuWidth, window.size.width - 56)) }
                }
            }
            .onChange(of: beside) { open = false }
        }
        // the keyboard of the screen behind would lie over the menu
        .onChange(of: open) { _, open in
            if open { UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil) }
        }
    }

    @ViewBuilder private func modal(width: CGFloat) -> some View {
        Color.black.opacity(0.5).ignoresSafeArea()
            .onTapGesture { show(false) }
            .gesture(closing)
            .accessibilityLabel(Text("close"))
            .accessibilityAddTraits(.isButton)
            .accessibilityIdentifier("menu_close")
            .transition(.opacity)
        menu.frame(width: width).background(theme.card.ignoresSafeArea())
            .simultaneousGesture(closing)
            .accessibilityElement(children: .contain)
            .accessibilityAddTraits(.isModal)
            .accessibilityAction(.escape) { show(false) }
            .transition(.move(edge: .leading))
    }

    /// a swipe back to the start side
    private var closing: some Gesture {
        DragGesture(minimumDistance: 24).onEnded { if along($0) < -60, abs($0.translation.height) < 60 { show(false) } }
    }

    private func opener(beside: Bool) -> (@MainActor @Sendable () -> Void)? {
        if beside { return nil }
        return { show(true) }
    }

    private func show(_ on: Bool) { withAnimation(still ? nil : .easeOut(duration: 0.22)) { open = on } }

    /// how far a finger went towards the end side
    private func along(_ drag: DragGesture.Value) -> CGFloat {
        direction == .rightToLeft ? -drag.translation.width : drag.translation.width
    }
}

/// Takes the screens behind the open menu from VoiceOver: the stack is UIKit's navigation controller, and SwiftUI's
/// `accessibilityHidden` around it does not reach its screens
private struct StackHidden: UIViewRepresentable {
    let hidden: Bool

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ view: UIView, context: Context) {
        guard let root = view.window?.rootViewController else { return }
        Self.stack(in: root)?.view.accessibilityElementsHidden = hidden
    }

    private static func stack(in controller: UIViewController) -> UINavigationController? {
        if let found = controller as? UINavigationController { return found }
        return controller.children.lazy.compactMap { stack(in: $0) }.first
    }
}

private struct OpenMenuKey: EnvironmentKey { static let defaultValue: (@MainActor @Sendable () -> Void)? = nil }

extension EnvironmentValues {
    /// opens the side menu; nil while it stands beside the screens
    var openMenu: (@MainActor @Sendable () -> Void)? {
        get { self[OpenMenuKey.self] }
        set { self[OpenMenuKey.self] = newValue }
    }
}

/// The button of the side menu, at the start of the bar
private struct MenuButton: ViewModifier {
    @Environment(\.openMenu) private var openMenu

    func body(content: Content) -> some View {
        content.toolbar {
            if let openMenu {
                ToolbarItem(placement: .topBarLeading) {
                    Button("menu", systemImage: "line.3.horizontal", action: openMenu).accessibilityIdentifier("menu_button")
                }
            }
        }
    }
}

extension View {
    func menuButton() -> some View { modifier(MenuButton()) }
}
