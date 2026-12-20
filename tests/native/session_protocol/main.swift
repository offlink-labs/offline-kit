import Foundation
import XPC

let policy = try JSONDecoder().decode(OfflineNetworkPolicy.self,
    from: Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])))
let controllerPeer = OfflinePeer.fixture(.controller, 1)
let providerPeer = OfflinePeer.fixture(.provider, 2)
let token = Data(repeating: 3, count: 32)
let grants = [SessionGrant(role: "browser", tokens: [token], bindings: ["ui":42001,"reader":42002])]
var checks = 0
func check(_ yes: Bool, _ label: String) {
    precondition(yes, label); checks += 1
}
func rejected(_ label: String, _ action: () throws -> Void) {
    do { try action(); preconditionFailure(label) } catch { checks += 1 }
}
final class Fixture {
    var now: UInt64 = 100
    var provider: ProviderSession!
    var controller: ControllerSession!
    init() throws {
        provider = try ProviderSession(controller: controllerPeer, policy: policy, admitted: grants, clock: { [unowned self] in self.now })
        controller = try ControllerSession(provider: providerPeer, hello: provider.hello, grants: grants, clock: { [unowned self] in self.now })
    }
    func prepare() throws -> (Data, Data) {
        let request = try controller.command(.prepare, lifetime: 1000)
        let ack = try provider.receive(request, from: controllerPeer)
        try controller.acknowledge(ack, from: providerPeer)
        return (request, ack)
    }
    func allows() -> Bool { provider.decision(token: token,host:"127.0.0.1",port:42001,transport:"tcp") }
}
func changed(_ bytes: Data, _ edit: (inout [String:Any]) -> Void) throws -> Data {
    var object = try JSONSerialization.jsonObject(with: bytes) as! [String:Any]
    edit(&object)
    return try JSONSerialization.data(withJSONObject: object)
}
let happy = try Fixture()
check(!happy.allows(), "denied before prepare")
let (_, ack) = try happy.prepare()
check(happy.allows(), "prepared decision")
check(!(try JSONDecoder().decode(SessionAcknowledgement.self,from:ack)).enforcementReady, "never ready")
happy.now = 900
let renewal = try happy.controller.command(.renew,lifetime:1000)
try happy.controller.acknowledge(happy.provider.receive(renewal,from:controllerPeer),from:providerPeer)
happy.now = 1200
check(happy.allows(), "renewed lease")
let revoke = try happy.controller.command(.revoke,lifetime:0)
try happy.controller.acknowledge(happy.provider.receive(revoke,from:controllerPeer),from:providerPeer)
check(!happy.allows(), "revoked")
rejected("revoked controller is terminal") { _ = try happy.controller.command(.renew,lifetime:1000) }

for edit: (inout [String:Any]) -> Void in [
    { $0["sequence"] = 2 }, { $0["sequence"] = 0 },
    { $0["operation"] = "renew" }, { $0["operation"] = "unknown" },
    { $0["lifetime"] = 0 }, { $0["lifetime"] = 5_000_000_001 },
    { var h = $0["hello"] as! [String:Any]; h["session"] = UUID().uuidString; $0["hello"] = h },
    { var h = $0["hello"] as! [String:Any]; h["epoch"] = UUID().uuidString; $0["hello"] = h },
    { var h = $0["hello"] as! [String:Any]; h["version"] = 2; $0["hello"] = h },
    { var h = $0["hello"] as! [String:Any]; h["policy"] = "stale"; $0["hello"] = h },
    { $0["grants"] = [] },
    { $0["grants"] = [["role":"browser","tokens":[Data(repeating:9,count:32).base64EncodedString()],"bindings":["ui":42001,"reader":42002]]] }
] {
    let f = try Fixture(); let request = try f.controller.command(.prepare,lifetime:1000)
    rejected("invalid command") { _ = try f.provider.receive(changed(request,edit),from:controllerPeer) }
    check(!f.allows(), "invalid command closes session")
    rejected("cannot retry after invalid command") { _ = try f.provider.receive(request,from:controllerPeer) }
}
for bytes in [Data(), Data("{".utf8), Data(repeating:32,count:SessionWire.maxBytes+1)] {
    let f = try Fixture(); rejected("bounded decoding") { _ = try f.provider.receive(bytes,from:controllerPeer) }
}
for peer in [OfflinePeer.fixture(.controller,9), OfflinePeer.fixture(.provider,1)] {
    let f = try Fixture(); let request = try f.controller.command(.prepare,lifetime:1000)
    rejected("wrong controller") { _ = try f.provider.receive(request,from:peer) }
}
let replay = try Fixture(); let (request,_) = try replay.prepare()
rejected("replayed request") { _ = try replay.provider.receive(request,from:controllerPeer) }
check(!replay.allows(), "replay closes prepared state")
let restart = try Fixture()
rejected("old provider epoch") { _ = try restart.provider.receive(request,from:controllerPeer) }
for time: UInt64 in [99,1100] {
    let f = try Fixture(); _ = try f.prepare(); f.now = time
    check(!f.allows(), "rollback or exact expiry denied")
    f.now = 200
    check(!f.allows(), "clock change cannot revive closed session")
}
let invalidated = try Fixture(); _ = try invalidated.prepare(); invalidated.provider.invalidate()
check(!invalidated.allows(), "connection or workspace invalidation")
let unknown = try Fixture(); _ = try unknown.prepare()
check(!unknown.provider.decision(token:Data(repeating:4,count:32),host:"127.0.0.1",port:42001,transport:"tcp"), "unadmitted process")
check(!unknown.provider.decision(token:token,host:"192.0.2.1",port:42001,transport:"tcp"), "external destination")
check(!unknown.provider.decision(token:token,host:"127.0.0.1",port:42001,transport:"udp"), "UDP denied")
for badGrants in [[], [SessionGrant(role:"unknown",tokens:[token],bindings:["ui":42001])],
                  [SessionGrant(role:"browser",tokens:[],bindings:["ui":42001,"reader":42002])],
                  [SessionGrant(role:"browser",tokens:[Data(count:31)],bindings:["ui":42001,"reader":42002])],
                  [SessionGrant(role:"browser",tokens:[token,token],bindings:["ui":42001,"reader":42002])],
                  [SessionGrant(role:"browser",tokens:[token],bindings:["ui":42001,"reader":42001])],
                  [SessionGrant(role:"browser",tokens:[token],bindings:["ui":0,"reader":42002])],
                  [SessionGrant(role:"browser",tokens:[token],bindings:["ui":42001])],
                  [grants[0],grants[0]]] {
    rejected("invalid trusted admission snapshot") { _ = try ProviderSession(controller:controllerPeer,policy:policy,admitted:badGrants) }
}
for variant in 0..<5 {
    let f = try Fixture(); let req = try f.controller.command(.prepare,lifetime:1000)
    let response = try f.provider.receive(req,from:controllerPeer)
    rejected("invalid acknowledgement") {
        switch variant {
        case 0: try f.controller.acknowledge(response,from:OfflinePeer.fixture(.provider,9))
        case 1: try f.controller.acknowledge(changed(response){$0["enforcementReady"] = true},from:providerPeer)
        case 2: f.now = 1100; try f.controller.acknowledge(response,from:providerPeer)
        case 3: try f.controller.acknowledge(response,from:providerPeer); try f.controller.acknowledge(response,from:providerPeer)
        default: try f.controller.acknowledge(changed(response){ var c = $0["command"] as! [String:Any];c["sequence"] = 2;$0["command"] = c },from:providerPeer)
        }
    }
    rejected("bad ack is terminal") { _ = try f.controller.command(.renew,lifetime:1000) }
}
let concurrent = try Fixture(); _ = try concurrent.controller.command(.prepare,lifetime:1000)
rejected("one outstanding request") { _ = try concurrent.controller.command(.prepare,lifetime:1000) }
let lost = try Fixture(); _ = try lost.prepare(); lost.controller.invalidate()
rejected("controller invalidation") { _ = try lost.controller.command(.renew,lifetime:1000) }
let delayed = try Fixture(); _ = try delayed.prepare(); delayed.now = 900
let delayedRequest = try delayed.controller.command(.renew,lifetime:1000)
let delayedAck = try delayed.provider.receive(delayedRequest,from:controllerPeer)
delayed.now = 1100
rejected("renewal ack cannot revive expired controller") { try delayed.controller.acknowledge(delayedAck,from:providerPeer) }
let missed = try Fixture(); _ = try missed.prepare(); missed.now = 1100
let expiredRenewal = SessionCommand(hello:missed.provider.hello,sequence:2,operation:.renew,grants:grants,lifetime:1000)
rejected("renew after expiry without a flow check") {
    _ = try missed.provider.receive(JSONEncoder().encode(expiredRenewal),from:controllerPeer)
}
let latency = try Fixture()
let latencyRequest = try latency.controller.command(.prepare,lifetime:1000)
latency.now = 500
let latencyAck = try latency.provider.receive(latencyRequest,from:controllerPeer)
try latency.controller.acknowledge(latencyAck,from:providerPeer)
latency.now = 1100
rejected("ack delay cannot extend controller lifetime") { _ = try latency.controller.command(.renew,lifetime:1000) }
let handshake = try Fixture(); handshake.now = 5_000_000_100
let latePrepare = SessionCommand(hello:handshake.provider.hello,sequence:1,operation:.prepare,grants:grants,lifetime:1000)
rejected("initial handshake timeout") { _ = try handshake.provider.receive(JSONEncoder().encode(latePrepare),from:controllerPeer) }
rejected("overflow safe initial clock") {
    _ = try ProviderSession(controller:controllerPeer,policy:policy,admitted:grants,clock:{ UInt64.max })
}
let slept = try Fixture(); _ = try slept.prepare(); slept.now += 10_000_000_000
check(!slept.allows(), "continuous time sleep jump expires lease")
for requirement in ["", "anchor apple", "not a signing requirement"] {
    let message = xpc_dictionary_create(nil,nil,0)
    xpc_dictionary_set_string(message,"identity","trusted-controller")
    rejected("payload cannot provide peer identity") {
        _ = try OfflinePeer.authenticate(message:message,pinnedRequirement:requirement,role:.controller)
    }
}
rejected("non-dictionary message") {
    _ = try OfflinePeer.authenticate(message:xpc_string_create("fixture"),pinnedRequirement:"anchor apple",role:.provider)
}
print("Session protocol fixtures passed: \(checks). Transport and activation remain gated.")
