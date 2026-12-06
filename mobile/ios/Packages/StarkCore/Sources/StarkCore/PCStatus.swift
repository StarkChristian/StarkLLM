import Foundation

/// `GET /phone/v1/status`: the desktop app's view of the PC (no paths, keys or file names). Android: `PcStatus`
public struct PCStatus: Decodable, Equatable, Sendable {
    public struct Backup: Decodable, Equatable, Sendable {
        public var enabled: Bool
        /// milliseconds since 1970
        public var lastSuccess: Double?
        public var nextDue: Double?
        public var failed: Bool

        enum CodingKeys: String, CodingKey { case enabled, lastSuccess, nextDue, lastError }

        public init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            enabled = try c.value(.enabled, false)
            lastSuccess = try c.decodeIfPresent(Double.self, forKey: .lastSuccess)
            nextDue = try c.decodeIfPresent(Double.self, forKey: .nextDue)
            failed = c.contains(.lastError) ? try !c.decodeNil(forKey: .lastError) : false
        }
    }

    public struct Protection: Decodable, Equatable, Sendable {
        public var enabled: Bool
        enum CodingKeys: String, CodingKey { case enabled }
        public init(from decoder: Decoder) throws {
            enabled = try decoder.container(keyedBy: CodingKeys.self).value(.enabled, false)
        }
    }

    public var version: String
    public var level: String
    /// the actions this device may start; none below the level "manage"
    public var actions: [String]
    public var backup: Backup?
    public var protection: Protection?
    /// the PC's privacy switch is not on "Connected" (fully offline or confidential); the PC then closes the phone link,
    /// so this is seen at most just before it does
    public var offline: Bool

    enum CodingKeys: String, CodingKey { case version, level, actions, backup, protection, offline }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        version = try c.value(.version, "")
        level = try c.value(.level, "work")
        actions = try c.value(.actions, [])
        backup = try c.decodeIfPresent(Backup.self, forKey: .backup)
        protection = try c.decodeIfPresent(Protection.self, forKey: .protection)
        offline = try c.value(.offline, false)
    }
}

/// `GET dashboard/system-status`: the engine's view (the AI model)
public struct EngineStatus: Decodable, Equatable, Sendable {
    public struct Part: Decodable, Equatable, Sendable {
        public var status: String
        public var name: String?
        enum CodingKeys: String, CodingKey { case status, name }
        public init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            status = try c.value(.status, "unknown")
            name = try c.decodeIfPresent(String.self, forKey: .name)
        }
    }

    public var textModel: Part?
    enum CodingKeys: String, CodingKey { case textModel = "text_model" }
    public init(from decoder: Decoder) throws {
        textModel = try decoder.container(keyedBy: CodingKeys.self).decodeIfPresent(Part.self, forKey: .textModel)
    }
}
