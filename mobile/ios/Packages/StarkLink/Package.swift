// swift-tools-version: 6.0
// StarkLink: the connection to the paired PC (docs/ios-companion-plan.md, section 3.1). The same pinned TLS and HTTP/1.1
// on every way: the home network (TCP), the direct way (TCP after the 68-byte preamble) and the relay (inside the
// WebSocket's binary frames). iOS's own stacks cannot run TLS over a byte stream the app provides, so this uses
// SwiftNIO and swift-nio-ssl (Apache 2.0, see NOTICE).
import PackageDescription

let package = Package(
    name: "StarkLink",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "StarkLink", targets: ["StarkLink"])],
    dependencies: [
        .package(path: "../StarkCore"),
        .package(url: "https://github.com/apple/swift-nio.git", exact: "2.105.2"),
        .package(url: "https://github.com/apple/swift-nio-ssl.git", exact: "2.37.8"),
    ],
    targets: [
        .target(name: "StarkLink", dependencies: [
            "StarkCore",
            .product(name: "NIOCore", package: "swift-nio"),
            .product(name: "NIOPosix", package: "swift-nio"),
            .product(name: "NIOHTTP1", package: "swift-nio"),
            .product(name: "NIOWebSocket", package: "swift-nio"),
            .product(name: "NIOSSL", package: "swift-nio-ssl"),
        ]),
        .testTarget(name: "StarkLinkTests", dependencies: ["StarkLink"]),
    ]
)
