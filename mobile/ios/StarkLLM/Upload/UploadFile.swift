import Foundation
import ImageIO
import UIKit
import UniformTypeIdentifiers

/// Why the PC refused a document or could not read it, in the user's words; nil for a code without a text of its own and
/// for an older PC, which sends no code: then the text stays what it was. The phone cannot re-index, it says where to.
enum UploadReason {
    static func text(_ code: String?, reindexHelps: Bool = false) -> String? {
        if reindexHelps { return String(localized: "upload_reason_reindex") }
        return switch code {
        case "unsupported_type": String(localized: "upload_reason_type")
        case "too_large": String(localized: "upload_too_large")
        case "empty_file": String(localized: "upload_reason_empty")
        case "disk_full": String(localized: "upload_reason_disk_full")
        case "save_failed": String(localized: "upload_reason_save_failed")
        case "index_model_mismatch": String(localized: "upload_reason_reindex")
        case "no_text": String(localized: "upload_reason_no_text")
        case "damaged_file": String(localized: "upload_reason_damaged")
        case "password_protected": String(localized: "upload_reason_password")
        case "embedding_unavailable": String(localized: "upload_reason_embedding")
        default: nil
        }
    }
}

/// A file on its way to the PC: the app's own copy, deleted after it was sent (or not); that of a cut upload when its card is closed.
struct UploadFile: Sendable {
    let url: URL
    let name: String

    enum Refused: Error, Equatable {
        case tooLarge, unreadable, noSpace, empty, type

        var text: String {
            switch self {
            case .tooLarge: String(localized: "upload_too_large")
            case .unreadable: String(localized: "upload_unreadable")
            case .noSpace: String(localized: "upload_no_space")
            // the same words as when the PC refuses it
            case .empty: String(localized: "upload_reason_empty")
            case .type: String(localized: "upload_reason_type")
            }
        }

        /// why the copy could not be made
        static func of(_ error: Error?) -> Refused {
            if let refused = error as? Refused { return refused }
            var next = error as NSError?
            while let e = next {
                if e.domain == NSCocoaErrorDomain, e.code == CocoaError.fileWriteOutOfSpace.rawValue { return .noSpace }
                if e.domain == NSPOSIXErrorDomain, [ENOSPC, EDQUOT].contains(Int32(e.code)) { return .noSpace }
                next = e.userInfo[NSUnderlyingErrorKey] as? NSError
            }
            return .unreadable
        }
    }

    /// the engine refuses more (documents.py, MAX_FILE_SIZE)
    static let maxSize = 100 * 1024 * 1024
    /// what the engine reads (documents.py, ALLOWED_EXTENSIONS), without recordings
    static let extensions: Set<String> = ["pdf", "txt", "png", "jpg", "jpeg", "webp", "tif", "tiff", "md", "markdown", "csv", "docx",
                                          "xlsx", "epub", "pptx", "html", "json", "xml", "log"]
    /// what "Files" and the share sheet offer
    static let types: [UTType] = [.pdf, .image, .text, .epub]
        + ["docx", "pptx", "xlsx"].compactMap { UTType(filenameExtension: $0) }

    var mimeType: String { UTType(filenameExtension: url.pathExtension)?.preferredMIMEType ?? "application/octet-stream" }

    /// the copy and its own folder
    func delete() { try? FileManager.default.removeItem(at: url.deletingLastPathComponent()) }

    static var directory: URL { FileManager.default.temporaryDirectory.appendingPathComponent("uploads", isDirectory: true) }

    /// at a fresh start of the app: copies left over (the app was ended while one was sent)
    static func clear() { try? FileManager.default.removeItem(at: directory) }

    /// a file the user chose; a photo in a format the PC does not read (HEIC) becomes a JPEG
    static func from(_ source: URL, maxPixels: Int? = nil,
                     protection: FileProtectionType = .completeUnlessOpen) throws -> UploadFile {
        let scoped = source.startAccessingSecurityScopedResource()
        defer { if scoped { source.stopAccessingSecurityScopedResource() } }
        let ext = source.pathExtension.lowercased()
        if !extensions.contains(ext) {
            guard UTType(filenameExtension: ext)?.conforms(to: .image) == true else { throw Refused.type }
            try check(source)
            return try from(imageData: try Data(contentsOf: source), name: source.deletingPathExtension().lastPathComponent,
                            maxPixels: maxPixels, protection: protection)
        }
        try check(source)
        return try write(name: source.lastPathComponent, protection) { try FileManager.default.copyItem(at: source, to: $0) }
    }

    private static func check(_ file: URL) throws {
        guard let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize else { throw Refused.unreadable }
        if size > maxSize { throw Refused.tooLarge }
        if size == 0 { throw Refused.empty }
    }

    /// a photo of the library, in its own format when the PC reads it, else as JPEG
    static func from(imageData data: Data, name: String? = nil, maxPixels: Int? = nil,
                     protection: FileProtectionType = .completeUnlessOpen) throws -> UploadFile {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil), let id = CGImageSourceGetType(source),
              let ext = UTType(id as String)?.preferredFilenameExtension else { throw Refused.unreadable }
        let base = name ?? photoName()
        if extensions.contains(ext) {
            if data.count > maxSize { throw Refused.tooLarge }
            return try write(name: "\(base).\(ext == "jpeg" ? "jpg" : ext)", protection) { try data.write(to: $0) }
        }
        if let maxPixels {
            let options = [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true,
                           kCGImageSourceThumbnailMaxPixelSize: maxPixels] as CFDictionary
            guard let small = CGImageSourceCreateThumbnailAtIndex(source, 0, options) else { throw Refused.unreadable }
            return try from(image: UIImage(cgImage: small), name: base, protection: protection)
        }
        guard let image = UIImage(data: data) else { throw Refused.unreadable }
        return try from(image: image, name: base, protection: protection)
    }

    /// a photo of the camera
    static func from(image: UIImage, name: String? = nil, protection: FileProtectionType = .completeUnlessOpen) throws -> UploadFile {
        guard let data = image.jpegData(compressionQuality: 0.9) else { throw Refused.unreadable }
        if data.count > maxSize { throw Refused.tooLarge }
        return try write(name: "\(name ?? photoName()).jpg", protection) { try data.write(to: $0) }
    }

    /// "Photo-2026-11-19-081500", with the word in the app's language
    static func photoName(_ date: Date = Date()) -> String {
        let f = DateFormatter()
        f.locale = Locale(identifier: "en_US_POSIX")
        f.dateFormat = "yyyy-MM-dd-HHmmss"
        // the mark in front of right-to-left texts does not belong into a file name
        let word = String(localized: "photo_file_prefix").replacingOccurrences(of: "\u{200F}", with: "")
        return word + "-" + f.string(from: date)
    }

    private static func write(name: String, _ protection: FileProtectionType, _ put: (URL) throws -> Void) throws -> UploadFile {
        let folder = directory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true,
                                                attributes: [.protectionKey: protection])
        var url = folder.appendingPathComponent(name)
        do {
            try put(url)
            // completeUnlessOpen: readable on while it is being sent, also when the device is locked meanwhile
            try FileManager.default.setAttributes([.protectionKey: protection], ofItemAtPath: url.path)
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            try url.setResourceValues(values)
        } catch {
            try? FileManager.default.removeItem(at: folder)
            throw error
        }
        return UploadFile(url: url, name: name)
    }
}
