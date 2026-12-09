// Draws one app icon PNG from a logo picture (PNG, or SVG as AppKit draws it): the logo centred on a square canvas, its width a given share of the canvas,
// on a background colour (opaque, no alpha channel: the App Store and Google Play want that) or on a clear ground
// (Android's adaptive foreground).
//   swift mobile/ios/scripts/make-icon.swift <logo.png|svg> <out.png> <size px> <share of the width> <#rrggbb | clear>
// scripts/render_icon.sh uses it to put Chrome's render of the gold mark on the app navy (scripts/gold_mobile_icons.sh).
import AppKit

let args = CommandLine.arguments
guard args.count == 6, let logo = NSImage(contentsOfFile: args[1]), let size = Int(args[3]), let share = Double(args[4]),
      size > 0, share > 0, share <= 1 else {
    FileHandle.standardError.write("usage: make-icon.swift <logo.png|svg> <out.png> <size px> <share 0-1> <#rrggbb|clear>\n".data(using: .utf8)!)
    exit(1)
}
let clear = args[5] == "clear"
var rgb: [Double] = [0, 0, 0]
if !clear {
    let hex = args[5].trimmingCharacters(in: CharacterSet(charactersIn: "#"))
    guard hex.count == 6, let v = UInt32(hex, radix: 16) else { FileHandle.standardError.write("bad colour\n".data(using: .utf8)!); exit(1) }
    rgb = [Double((v >> 16) & 255) / 255, Double((v >> 8) & 255) / 255, Double(v & 255) / 255]
}
let space = CGColorSpace(name: CGColorSpace.sRGB)!
let ctx = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
if !clear {
    ctx.setFillColor(CGColor(srgbRed: rgb[0], green: rgb[1], blue: rgb[2], alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: size, height: size))
}
let side = Double(size) * share
let origin = (Double(size) - side) / 2
ctx.interpolationQuality = .high
NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)
logo.draw(in: NSRect(x: origin, y: origin, width: side, height: side))
NSGraphicsContext.current = nil
var image = ctx.makeImage()!
if !clear {
    // drop the alpha channel: the background is opaque everywhere
    let opaque = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                           bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
    opaque.draw(image, in: CGRect(x: 0, y: 0, width: size, height: size))
    image = opaque.makeImage()!
}
let rep = NSBitmapImageRep(cgImage: image)
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: args[2]))
