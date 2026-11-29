import SwiftUI

@main
struct StarkLLMApp: App {
    init() { UploadFile.clear() }

    var body: some Scene {
        WindowGroup {
            RootView()
                .tint(Brand.violet)
        }
    }
}
