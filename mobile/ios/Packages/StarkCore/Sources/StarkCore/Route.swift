/// The way the last answer came: the home network, directly while away from home, or through the StarkLLM relay
public enum Route: String, Sendable {
    case home, direct, relay
}

/// One way to the PC: one of its home addresses, the direct way or the relay
public enum Way: Hashable, Sendable {
    case home(String)
    case direct
    case relay

    var route: Route {
        switch self {
        case .home: .home
        case .direct: .direct
        case .relay: .relay
        }
    }
}

/// The order in which the ways to the PC are tried: the PC's home addresses, then the direct way, then the relay. The
/// way that answered last goes first; after a minute away from home the home addresses go first again (`homeAgain`);
/// the direct way always comes before the relay when there is one. (Android: `routeOrder` in `Direct.kt`)
public func routeOrder(home: [String], direct: Bool, relay: Bool, current: Way?, homeAgain: Bool) -> [Way] {
    let ways = home.map(Way.home) + (direct ? [.direct] : []) + (relay ? [.relay] : [])
    if homeAgain { return ways }
    let first = (current == .relay && direct) ? Way.direct : current
    guard let first, ways.contains(first) else { return ways }
    return [first] + ways.filter { $0 != first }
}
