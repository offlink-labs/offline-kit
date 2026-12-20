import Foundation

// Pure decision engine. Inputs must eventually come from the authenticated
// controller/provider channel, never from an environment variable or status file.
struct OfflineNetworkPolicy: Decodable {
    struct Network: Decodable {
        let host: String
        let transport: String
        let roles: [String: [String]]
    }
    let schema: Int
    let id: String
    let network: Network

    func permits(role: String, host: String, port: Int, transport: String,
                 bindings: [String: Int]) -> Bool {
        guard schema == 1, id == "offline-local-v1", host == network.host,
              transport == network.transport, (1...65535).contains(port) else { return false }
        return (network.roles[role] ?? []).contains { bindings[$0] == port }
    }
}

struct OfflineSessionLease {
    let policyID: String
    let role: String
    let processAuditTokens: Set<Data>
    let bindings: [String: Int]
    let issued: UInt64
    let expires: UInt64
    var revoked: Bool = false

    func permits(policy: OfflineNetworkPolicy, token: Data?, host: String,
                 port: Int, transport: String, now: UInt64) -> Bool {
        guard !revoked, policyID == policy.id, now >= issued, now < expires,
              expires > issued, expires - issued <= 5_000_000_000,
              let token, token.count == 32, processAuditTokens.contains(token) else { return false }
        return policy.permits(role: role, host: host, port: port,
                              transport: transport, bindings: bindings)
    }
}
