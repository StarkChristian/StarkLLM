// swift-tools-version: 6.0
// StarkCore: the phone link's rules without networking or UI (docs/ios-companion-plan.md, section 4): the pairing code,
// the certificate pin, the models, the error codes, the order of the ways and the direct way's preamble. Pure Swift, so
// its tests run with `swift test` on a Mac as well as in the iOS Simulator.
import PackageDescription

let package = Package(
    name: "StarkCore",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "StarkCore", targets: ["StarkCore"])],
    targets: [
        .target(name: "StarkCore"),
        .testTarget(name: "StarkCoreTests", dependencies: ["StarkCore"]),
    ]
)
