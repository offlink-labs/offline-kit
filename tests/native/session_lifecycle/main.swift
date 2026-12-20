import Foundation
import Darwin
import XPC

let args = CommandLine.arguments
if args[1] == "child" {
    try Data("started".utf8).write(to: URL(fileURLWithPath: args[2]))
    while true { sleep(1) }
}
let mode = args[1]
let policy = try JSONDecoder().decode(OfflineNetworkPolicy.self, from: Data(contentsOf: URL(fileURLWithPath: args[2])))
let requirement = args[3], marker = args[4]
let executable = URL(fileURLWithPath: args[0]).standardizedFileURL.path
let bindings = ["browser": ["ui":42001,"reader":42002]]
var checks = 0
func check(_ yes: Bool, _ label: String) { precondition(yes, label); checks += 1 }
func reject(_ label: String, _ action: () throws -> Void) {
    do { try action(); preconditionFailure(label) } catch { checks += 1 }
}

if mode == "unit" {
    let child = try AdmittedProcess.spawnSuspended(executable: executable, arguments: ["child",marker], role: "browser", requirement: requirement)
    check(child.token.count == 32 && child.valid(), "real owned audit identity")
    check(!FileManager.default.fileExists(atPath: marker), "suspended child has not executed")
    check(!AdmittedProcess.verify(token: child.token, requirement: "identifier \"org.offlink.wrong\""), "wrong signature rejected")
    var reused = child.token; reused[31] ^= 1
    check(!AdmittedProcess.verify(token: reused, requirement: requirement), "PID generation mismatch rejected")
    check(!AdmittedProcess.verify(token: Data(count:31), requirement: requirement), "short audit token rejected")
    try child.resumeFixture()
    for _ in 0..<100 where !FileManager.default.fileExists(atPath: marker) { usleep(10_000) }
    check(FileManager.default.fileExists(atPath: marker), "fixture-only resume executes child")
    child.stop(); child.stop()
    check(!child.valid() && !AdmittedProcess.verify(token: child.token, requirement: requirement), "stopped child reaped")
    try FileManager.default.removeItem(atPath: marker)
    reject("wrong role") { _ = try AdmittedProcess.spawnSuspended(executable: executable, arguments: [], role: "unknown", requirement: requirement) }
    reject("wrong code pin") { _ = try AdmittedProcess.spawnSuspended(executable: executable, arguments: ["child",marker], role: "browser", requirement: "identifier \"org.offlink.wrong\"") }
    check(!FileManager.default.fileExists(atPath: marker), "failed admission did not execute")
    let broker = ProcessAdmission()
    let token = try broker.launch(executable: executable, arguments: ["child",marker], role: "browser", requirement: requirement)
    let grants = try broker.seal(bindings: bindings)
    check(grants[0].tokens == [token] && broker.valid(), "sealed grants derive from owned process")
    reject("sealed roster cannot change") { _ = try broker.launch(executable: executable, arguments: [], role: "browser", requirement: requirement) }
    reject("snapshot cannot be resealed") { _ = try broker.seal(bindings: bindings) }
    broker.stop(); check(!broker.valid(), "broker stops owned child")
    check(!AdmittedProcess.verify(token: token, requirement: requirement), "broker cleanup reaps child")

    // Production lifecycle rejects unauthenticated local dictionaries and cleans up.
    let owner = ProcessAdmission()
    let owned = try owner.launch(executable: executable, arguments: ["child",marker], role: "browser", requirement: requirement)
    let runtime = try NativeSessionLifecycle(admission: owner, bindings: bindings, policy: policy, controllerRequirement: requirement)
    check(!runtime.enforcementReady, "activation never ready")
    reject("forged local frame") { _ = try runtime.handle(SessionFrame.make("hello")) }
    check(!AdmittedProcess.verify(token: owned, requirement: requirement), "failed handshake reaps child")

    // Synthetic flows exercise the same registry and session invalidation hooks.
    let peer = OfflinePeer.fixture(.controller, 1)
    for reason in ["revoke","expire","clock","invalid","workspace","disconnect","provider-stop"] {
        var now: UInt64 = 100
        let table = ManagedFlows()
        var drops = 0
        let s = try ProviderSession(controller: peer, policy: policy, admitted: grants, clock: { now }, onInvalidation: { table.invalidate() })
        func command(_ op: SessionCommand.Operation, _ seq: UInt64, _ lifetime: UInt64) throws -> Data {
            try JSONEncoder().encode(SessionCommand(hello:s.hello,sequence:seq,operation:op,grants:grants,lifetime:lifetime))
        }
        check(!table.open(id:UUID(),token:token,host:"127.0.0.1",port:42001,transport:"tcp",permits:s.decision,drop:{drops += 1}), "before prepare")
        _ = try s.receive(command(.prepare,1,1000),from:peer)
        let first = UUID(), second = UUID()
        for id in [first,second] { check(table.open(id:id,token:token,host:"127.0.0.1",port:42001,transport:"tcp",permits:s.decision,drop:{drops += 1}), "tracked flow") }
        check(table.permitsData(id:first,permits:s.decision), "data rechecked")
        check(!table.open(id:UUID(),token:reused,host:"127.0.0.1",port:42001,transport:"tcp",permits:s.decision,drop:{}), "unknown child denied")
        check(!table.open(id:UUID(),token:token,host:"192.0.2.1",port:42001,transport:"tcp",permits:s.decision,drop:{}), "forbidden target denied")
        switch reason {
        case "revoke": _ = try s.receive(command(.revoke,2,0),from:peer)
        case "expire": now = 1100; check(!s.valid(), "idle lease expiry")
        case "clock": now = 99; check(!s.valid(), "clock rollback")
        case "invalid": reject("malformed command") { _ = try s.receive(Data("{".utf8),from:peer) }
        default: s.invalidate()
        }
        check(drops == 2, "all existing flows revoked: " + reason)
        check(!table.permitsData(id:first,permits:s.decision), "no data after revocation")
        check(!table.open(id:UUID(),token:token,host:"127.0.0.1",port:42001,transport:"tcp",permits:s.decision,drop:{}), "no new flow after revocation")
        s.invalidate(); table.invalidate(); check(drops == 2,"idempotent revoke")
    }
    let bounded = ManagedFlows(capacity: 1); var drops = 0; let id = UUID()
    check(bounded.open(id:id,token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in true},drop:{drops += 1}),"bounded table opens")
    check(!bounded.open(id:UUID(),token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in true},drop:{}),"table exhaustion fails closed")
    check(drops == 1,"exhaustion revokes existing flow")
    let race = ManagedFlows()
    check(!race.open(id:UUID(),token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in race.invalidate(); return true},drop:{}), "revocation between decision and registration")
    let dataRace = ManagedFlows(); let dataID = UUID(); var dataDrops = 0
    check(dataRace.open(id:dataID,token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in true},drop:{dataDrops += 1}), "data race setup")
    check(!dataRace.permitsData(id:dataID,permits:{_,_,_,_ in dataRace.invalidate(); return true}), "revocation during data decision")
    check(dataDrops == 1, "data race drops once")
    let duplicate = ManagedFlows(); let duplicateID = UUID(); var duplicateDrops = 0
    _ = duplicate.open(id:duplicateID,token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in true},drop:{duplicateDrops += 1})
    check(!duplicate.open(id:duplicateID,token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in true},drop:{}), "duplicate flow fails closed")
    check(duplicateDrops == 1, "duplicate revokes existing record")
    let finished = ManagedFlows(); let finishedID = UUID(); var finishedDrops = 0
    _ = finished.open(id:finishedID,token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in true},drop:{finishedDrops += 1})
    finished.finished(id:finishedID); finished.invalidate()
    check(finishedDrops == 0,"completed flow released")
    for allowed in [true, false] {
        let replacement = ManagedFlows(); let id = UUID(); var replacementDrops = 0
        check(replacement.open(id:id,token:token,host:"127.0.0.1",port:1,transport:"tcp",permits:{_,_,_,_ in true},drop:{}), "original generation")
        let stale = replacement.permitsData(id:id,permits:{_,_,_,_ in
            replacement.finished(id:id)
            precondition(replacement.open(id:id,token:reused,host:"127.0.0.1",port:2,transport:"tcp",permits:{_,_,_,_ in true},drop:{replacementDrops += 1}))
            return allowed
        })
        check(!stale,"stale data decision cannot authorize a replacement flow")
        check(replacement.permitsData(id:id,permits:{ actual,_,port,_ in actual == reused && port == 2 }),"stale denial cannot remove replacement flow")
        check(replacementDrops == 0,"replacement has not been revoked by stale decision")
        replacement.invalidate()
        check(replacementDrops == 1,"replacement retains its own teardown")
    }
    print("Admission and lifecycle checks passed: \(checks)")
    exit(0)
}

let service = args[5], statePath = args[6], caseName = args[7]
let queue = DispatchQueue(label:"org.offlink.lifecycle-fixture")
if mode == "server" {
    let broker = ProcessAdmission()
    let token = try broker.launch(executable:executable,arguments:["child",marker],role:"browser",requirement:requirement)
    let lifecycle = try NativeSessionLifecycle(admission:broker,bindings:bindings,policy:policy,controllerRequirement:requirement)
    try JSONEncoder().encode(lifecycle.grants).write(to:URL(fileURLWithPath:statePath+".grants"))
    final class Counter {
        private let lock = NSLock(); private var count = 0
        func increment() { lock.lock(); count += 1; lock.unlock() }
        var value: Int { lock.lock(); defer { lock.unlock() }; return count }
    }
    var opened = false; let drops = Counter()
    let created: xpc_connection_t? = xpc_connection_create_mach_service(service,queue,UInt64(XPC_CONNECTION_MACH_SERVICE_LISTENER))
    guard let listener = created else { exit(2) }
    var owner: NativeProviderConnection?
    xpc_connection_set_event_handler(listener) { connection in
        precondition(owner == nil)
        owner = try! NativeProviderConnection(connection:connection,lifecycle:lifecycle)
        owner?.afterMessage = {
            if !opened {
                let first = lifecycle.openFlow(id:UUID(),token:token,host:"127.0.0.1",port:42001,transport:"tcp",drop:{drops.increment()})
                if first {
                    opened = true
                    precondition(lifecycle.openFlow(id:UUID(),token:token,host:"127.0.0.1",port:42002,transport:"tcp",drop:{drops.increment()}))
                }
            }
            if caseName == "workspace" && opened { lifecycle.stop() }
        }
    }
    // Check from the serial fixture queue; lifecycle revocation callbacks may be
    // issued on its timer thread, so the actual counter is protected below.
    let timer = DispatchSource.makeTimerSource(queue:queue)
    timer.schedule(deadline:.now(),repeating:.milliseconds(50))
    timer.setEventHandler {
        if !broker.valid() {
            let result: [String:Any] = ["opened":opened,"drops":drops.value,"child_reaped":!AdmittedProcess.verify(token:token,requirement:requirement),"child_executed":FileManager.default.fileExists(atPath:marker)]
            try! JSONSerialization.data(withJSONObject:result).write(to:URL(fileURLWithPath:statePath),options:.atomic)
        }
    }
    timer.resume(); xpc_connection_resume(listener)
    print("READY"); fflush(stdout); dispatchMain()
}
let grants = try JSONDecoder().decode([SessionGrant].self,from:Data(contentsOf:URL(fileURLWithPath:statePath+".grants")))
let created: xpc_connection_t? = xpc_connection_create_mach_service(service,queue,0)
guard let connection = created else { exit(2) }
let controller = ControllerChannel(requirement:requirement,grants:grants)
xpc_connection_set_event_handler(connection) { frame in if xpc_get_type(frame) == XPC_TYPE_ERROR { controller.invalidate() } }
xpc_connection_resume(connection)
func exchange(_ frame:xpc_object_t) throws -> xpc_object_t {
    let semaphore = DispatchSemaphore(value:0)
    final class Box { var reply:xpc_object_t? }; let box = Box()
    xpc_connection_send_message_with_reply(connection,frame,queue) { reply in box.reply = reply; semaphore.signal() }
    guard semaphore.wait(timeout:.now()+3) == .success, let reply = box.reply, xpc_get_type(reply) == XPC_TYPE_DICTIONARY else { throw SessionError.closed }
    return reply
}
try controller.acceptHello(exchange(SessionFrame.make("hello")))
let prepareStarted = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)
// Non-expiry cases must finish well before their lease can supply teardown.
let lifetime: UInt64 = caseName == "expire" ? 500_000_000 : SessionWire.maxLifetime
try controller.acceptAck(exchange(controller.command(.prepare,lifetime:lifetime)))
if caseName == "revoke" { try controller.acceptAck(exchange(controller.command(.revoke,lifetime:0))) }
if caseName == "disconnect" { xpc_connection_cancel(connection) }
if ["revoke", "expire", "workspace", "disconnect"].contains(caseName) {
    let observationDeadline = prepareStarted + 4_000_000_000
    while !FileManager.default.fileExists(atPath:statePath),
          clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW) < observationDeadline { usleep(10_000) }
    precondition(clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW) < observationDeadline
                 && FileManager.default.fileExists(atPath:statePath),
                 "teardown not observed within the trigger-specific window")
    let state = try JSONSerialization.jsonObject(with:Data(contentsOf:URL(fileURLWithPath:statePath))) as! [String:Any]
    precondition(state["drops"] as? Int == 2 && state["child_reaped"] as? Bool == true)
    print(caseName == "disconnect" ? "PASS teardown observed after client cancel before exit"
          : "PASS teardown observed before client disconnect")
}
xpc_connection_cancel(connection)
print("PASS lifecycle client \(caseName)")
