// Makes the app icon (1024 x 1024, no transparency, as the App Store requires) from the logo SVG:
// the logo on StarkLLM's navy (#0a0d14), centred, at 78 % of the width.
//   swift mobile/ios/scripts/make-icon.swift frontend/public/logo-gold.svg \
//     mobile/ios/StarkLLM/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon.png
import AppKit

let args = CommandLine.arguments
guard args.count == 3, let logo = NSImage(contentsOfFile: args[1]) else {
    FileHandle.standardError.write("usage: make-icon.swift <logo.svg> <out.png>\n".data(using: .utf8)!)
    exit(1)
}
let size = 1024
let space = CGColorSpace(name: CGColorSpace.sRGB)!
let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
ctx.setFillColor(CGColor(srgbRed: 0x0a / 255.0, green: 0x0d / 255.0, blue: 0x14 / 255.0, alpha: 1))
ctx.fill(CGRect(x: 0, y: 0, width: size, height: size))
let side = Double(size) * 0.78
let origin = (Double(size) - side) / 2
NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)
logo.draw(in: NSRect(x: origin, y: origin, width: side, height: side))
NSGraphicsContext.current = nil
// drop the alpha channel: the background is opaque everywhere
let opaque = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                       bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
opaque.draw(ctx.makeImage()!, in: CGRect(x: 0, y: 0, width: size, height: size))
let rep = NSBitmapImageRep(cgImage: opaque.makeImage()!)
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: args[2]))
