import SwiftUI
import Testing
import UIKit
@testable import StarkLLM

/// The screens behind the open side menu are taken from VoiceOver, and given back when it closes (UI tests cannot tell:
/// their tree lists hidden elements too)
@MainActor
struct AppShellTests {
    @Observable final class Menu { var open = false }

    private struct Shell: View {
        @Bindable var menu: Menu
        var body: some View {
            AppShell(open: $menu.open, atHome: true) { Text(verbatim: "menu") } content: {
                NavigationStack { Text(verbatim: "home").navigationTitle(Text(verbatim: "Home")) }
            }
        }
    }

    private func stack(in controller: UIViewController) -> UINavigationController? {
        (controller as? UINavigationController) ?? controller.children.lazy.compactMap { stack(in: $0) }.first
    }

    /// whether the stack is hidden before, while and after the menu is open, in a window of this width
    private func hidden(width: CGFloat) async throws -> [Bool] {
        let menu = Menu()
        let scene = try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first)
        let window = UIWindow(windowScene: scene)
        window.frame = CGRect(x: 0, y: 0, width: width, height: 700)
        let host = UIHostingController(rootView: Shell(menu: menu))
        window.rootViewController = host
        window.isHidden = false
        defer { window.isHidden = true }
        var found: [Bool] = []
        for open in [false, true, false] {
            menu.open = open
            try await Task.sleep(for: .milliseconds(400))
            window.layoutIfNeeded()
            found.append(try #require(stack(in: host)).view.accessibilityElementsHidden)
        }
        return found
    }

    @Test func theScreensAreHiddenWhileTheMenuLiesOverThem() async throws {
        #expect(try await hidden(width: 390) == [false, true, false])
    }

    @Test func besideTheMenuTheyAreNot() async throws {
        #expect(try await hidden(width: 1000) == [false, false, false])
    }
}
