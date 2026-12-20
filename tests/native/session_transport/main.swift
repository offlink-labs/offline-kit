import Foundation
import XPC
import Darwin

// Disposable launchd fixture. No NetworkExtension, browser or user data.
let args = CommandLine.arguments
let mode = args[1], service = args[2], requirement = args[3]
let policy = try JSONDecoder().decode(OfflineNetworkPolicy.self,from:Data(contentsOf:URL(fileURLWithPath:args[4])))
let grants = [SessionGrant(role:"browser",tokens:[Data(repeating:3,count:32)],bindings:["ui":42001,"reader":42002])]
let queue = DispatchQueue(label:"org.offlink.session-fixture")
if mode == "server" {
    let createdListener: xpc_connection_t? = xpc_connection_create_mach_service(service,queue,UInt64(XPC_CONNECTION_MACH_SERVICE_LISTENER))
    guard let listener = createdListener else { exit(2) }
    xpc_connection_set_event_handler(listener) { connection in
        guard xpc_get_type(connection) == XPC_TYPE_CONNECTION else { exit(2) }
        let channel = ProviderChannel(requirement:requirement,policy:policy,admitted:grants)
        xpc_connection_set_event_handler(connection) { frame in
            guard xpc_get_type(frame) != XPC_TYPE_ERROR else { channel.invalidate(); return }
            do { let reply = try channel.handle(frame); xpc_connection_send_message(connection,reply) }
            catch { fputs("provider rejected: \(error)\n", stderr); channel.invalidate(); xpc_connection_cancel(connection) }
        }
        xpc_connection_resume(connection)
    }
    xpc_connection_resume(listener)
    fputs("server ready\n",stderr)
    dispatchMain()
}
let createdConnection: xpc_connection_t? = xpc_connection_create_mach_service(service,queue,0)
guard let connection = createdConnection else { exit(2) }
let channel = ControllerChannel(requirement:requirement,grants:grants)
xpc_connection_set_event_handler(connection) { event in
    if xpc_get_type(event) == XPC_TYPE_ERROR { channel.invalidate() }
}
xpc_connection_resume(connection)
func exchange(_ request: xpc_object_t) throws -> xpc_object_t {
    let done = DispatchSemaphore(value:0)
    final class Reply { var value: xpc_object_t? }
    let reply = Reply()
    xpc_connection_send_message_with_reply(connection,request,queue) { frame in reply.value = frame; done.signal() }
    let wait = done.wait(timeout:.now()+10)
    if let r = reply.value, xpc_get_type(r) == XPC_TYPE_ERROR {
        print("xpc error invalid=\(r === XPC_ERROR_CONNECTION_INVALID) interrupted=\(r === XPC_ERROR_CONNECTION_INTERRUPTED)")
    }
    guard wait == .success, let result = reply.value,
          xpc_get_type(result) == XPC_TYPE_DICTIONARY else {
        channel.invalidate(); xpc_connection_cancel(connection); throw SessionError.closed
    }
    return result
}
var stage = "hello"
do {
    let helloReply = try exchange(SessionFrame.make("hello"))
    stage = "provider-auth"
    try channel.acceptHello(helloReply)
    if mode == "oversize" {
        stage = "oversize"
        let frame = try SessionFrame.make("command")
        Data(repeating:1,count:SessionWire.maxBytes+1).withUnsafeBytes {
            xpc_dictionary_set_data(frame,"payload",$0.baseAddress!,$0.count)
        }
        _ = try exchange(frame)
        exit(3)
    }
    let prepare = try channel.command(.prepare,lifetime:2_000_000_000)
    try channel.acceptAck(exchange(prepare))
    if mode == "interrupted" {
        stage = "interrupted"
        print("READY interruption"); fflush(stdout)
        Thread.sleep(forTimeInterval:1)
        try channel.acceptAck(exchange(channel.command(.renew,lifetime:2_000_000_000)))
        exit(3)
    }
    if mode == "replay" { stage = "replay"; _ = try exchange(prepare); exit(3) }
    if mode == "expire" { stage = "expire"; Thread.sleep(forTimeInterval:2.1); _ = try exchange(prepare); exit(3) }
    try channel.acceptAck(exchange(channel.command(.renew,lifetime:2_000_000_000)))
    try channel.acceptAck(exchange(channel.command(.revoke,lifetime:0)))
    print("PASS authenticated prepare/renew/revoke; enforcement unavailable")
    xpc_connection_cancel(connection)
    exit(mode == "allow" ? 0 : 3)
} catch {
    xpc_connection_cancel(connection)
    let expected = ["wrong-client":"hello", "wrong-provider":"provider-auth", "oversize":"oversize", "replay":"replay", "expire":"expire", "interrupted":"interrupted"]
    guard expected[mode] == stage else { print("FAIL \(mode) at \(stage): \(error)"); exit(1) }
    print("PASS rejected \(mode)"); exit(0)
}
