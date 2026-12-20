import Foundation

let policy = try JSONDecoder().decode(OfflineNetworkPolicy.self,
    from: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
let token = Data(repeating: 7, count: 32)
var lease = OfflineSessionLease(policyID: policy.id, role: "browser",
    processAuditTokens: [token], bindings: ["ui": 42001, "reader": 42002],
    issued: 100, expires: 1000)
var checks = 0
func check(_ result: Bool, _ expected: Bool) {
    precondition(result == expected, "Native policy fixture failed")
    checks += 1
}
func allows(_ host: String = "127.0.0.1", _ port: Int = 42001,
            _ transport: String = "tcp", _ identity: Data? = token,
            _ now: UInt64 = 200) -> Bool {
    return lease.permits(policy: policy, token: identity, host: host,
                         port: port, transport: transport, now: now)
}
check(allows(), true)
check(allows("127.0.0.1",42002), true)
for host in ["192.0.2.1", "2001:db8::1", "::1", "::ffff:127.0.0.1", "localhost", "example.invalid"] {
    check(allows(host), false)
}
for port in [0, 53, 443, 42003, 65536] { check(allows("127.0.0.1",port), false) }
check(allows("127.0.0.1",42001,"udp"), false)
check(allows("127.0.0.1",42001,"tcp",nil), false)
check(allows("127.0.0.1",42001,"tcp",Data(repeating: 8,count:32)), false)
check(allows("127.0.0.1",42001,"tcp",token,99), false)
check(allows("127.0.0.1",42001,"tcp",token,1000), false)
lease.revoked = true
check(allows(), false)
check(policy.permits(role:"unknown",host:"127.0.0.1",port:42001,transport:"tcp",bindings:["ui":42001]), false)
check(policy.permits(role:"backend",host:"127.0.0.1",port:42001,transport:"tcp",bindings:["ui":42001]), false)
for (identity, issued, expires) in [("stale-policy", UInt64(100), UInt64(1000)),
                                   (policy.id, UInt64(100), UInt64(100)),
                                   (policy.id, UInt64(100), UInt64(5_000_000_101))] {
    lease = OfflineSessionLease(policyID: identity, role: "browser",
        processAuditTokens: [token], bindings: ["ui":42001], issued: issued, expires: expires)
    check(allows(), false)
}
lease = OfflineSessionLease(policyID: policy.id, role: "browser",
    processAuditTokens: [Data(repeating:7,count:31)], bindings: ["ui":42001], issued:100, expires:1000)
check(allows("127.0.0.1",42001,"tcp",Data(repeating:7,count:31)), false)
print("Native policy fixtures passed: \(checks)")
