import StarkCore

/// `work`, given up after `limit`: the PC is then silent
func limited<T: Sendable>(_ limit: Duration, _ work: @escaping @Sendable () async throws -> T) async throws -> T {
    try await withThrowingTaskGroup(of: T.self) { group in
        group.addTask { try await work() }
        group.addTask {
            try await Task.sleep(for: limit)
            throw APIError(.noAnswer)
        }
        defer { group.cancelAll() }
        guard let first = try await group.next() else { throw APIError(.noAnswer) }
        return first
    }
}
