import SwiftUI

/// The first start (the Android app's IntroScreen): three short pages with Lucy, then how to pair. Shown until it was
/// read or skipped once, or a PC is paired.
struct IntroView: View {
    static let key = "introSeen"
    let done: () -> Void
    @State private var page = 0
    @Environment(\.appTheme) private var theme
    @Environment(\.accessibilityReduceMotion) private var still
    @Environment(\.verticalSizeClass) private var height
    @Environment(\.dynamicTypeSize) private var size
    @AccessibilityFocusState private var titleFocused: Bool

    private static let pages: [(title: LocalizedStringKey, text: LocalizedStringKey)] = [
        ("intro1_title", "intro1_body_ios"), ("intro2_title", "intro2_body"), ("intro3_title", "intro3_body_ios"),
    ]
    private var last: Bool { page == Self.pages.count - 1 }

    var body: some View {
        VStack(spacing: 0) {
            // scrolls when large text does not fit (or the phone is held sideways), else in the middle
            GeometryReader { space in
                ScrollView {
                    VStack(spacing: 14) {
                        if height != .compact, !size.isAccessibilitySize {
                            Brand.lucy.resizable().scaledToFit().frame(width: 170, height: 170).padding(.bottom, 14).accessibilityHidden(true)
                        }
                        Text(Self.pages[page].title).appFont(.title, weight: .bold)
                            .accessibilityAddTraits(.isHeader)
                            .accessibilityFocused($titleFocused)
                        Text(Self.pages[page].text).appFont(.title3).foregroundStyle(Brand.quiet)
                    }
                    .multilineTextAlignment(.center)
                    .id(page)
                    .transition(still ? .identity : .opacity)
                    .padding(24)
                    .frame(maxWidth: Layout.readableWidth)
                    .frame(maxWidth: .infinity, minHeight: space.size.height)
                }
                .scrollBounceBehavior(.basedOnSize)
            }
            VStack(spacing: 16) {
                HStack(spacing: 8) {
                    ForEach(Self.pages.indices, id: \.self) { i in
                        Capsule().fill(i == page ? AnyShapeStyle(theme.tint) : AnyShapeStyle(Brand.quiet.opacity(0.4)))
                            .frame(width: i == page ? 22 : 8, height: 8)
                    }
                }
                .accessibilityHidden(true)
                Button {
                    if last { done() } else {
                        withAnimation(still ? nil : .easeOut(duration: 0.2)) { page += 1 }
                        titleFocused = true
                    }
                } label: {
                    Text(last ? "intro_start" : "intro_next").frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent).tint(theme.fill).controlSize(.large)
                .accessibilityIdentifier("intro_next")
            }
            .padding(.horizontal, 24).padding(.top, 14).padding(.bottom, 16)
            .frame(maxWidth: Layout.readableWidth)
        }
        .toolbar {
            if !last {
                ToolbarItem(placement: .topBarTrailing) { Button("intro_skip", action: done).accessibilityIdentifier("intro_skip") }
            }
        }
    }
}
