import Foundation
import XPC

// One frame format in both directions. Bound data before copying or decoding.
enum SessionFrame {
    static func make(_ kind: String, _ bytes: Data = Data(), replyingTo: xpc_object_t? = nil) throws -> xpc_object_t {
        guard bytes.count <= SessionWire.maxBytes else { throw SessionError.invalid }
        let frame: xpc_object_t
        if let request = replyingTo {
            guard let reply = xpc_dictionary_create_reply(request) else { throw SessionError.invalid }
            frame = reply
        } else { frame = xpc_dictionary_create(nil, nil, 0) }
        xpc_dictionary_set_string(frame, "kind", kind)
        if bytes.isEmpty {
            var empty: UInt8 = 0
            withUnsafePointer(to: &empty) { xpc_dictionary_set_data(frame, "payload", $0, 0) }
        } else {
            bytes.withUnsafeBytes { xpc_dictionary_set_data(frame, "payload", $0.baseAddress!, $0.count) }
        }
        return frame
    }
    static func read(_ frame: xpc_object_t, expected: String) throws -> Data {
        guard xpc_get_type(frame) == XPC_TYPE_DICTIONARY, xpc_dictionary_get_count(frame) == 2,
              let kind = xpc_dictionary_get_value(frame, "kind"), xpc_get_type(kind) == XPC_TYPE_STRING,
              xpc_string_get_length(kind) <= 16 else { throw SessionError.invalid }
        let characters: UnsafePointer<CChar>? = xpc_string_get_string_ptr(kind)
        guard let string = characters, String(cString: string) == expected,
              let payload = xpc_dictionary_get_value(frame, "payload"), xpc_get_type(payload) == XPC_TYPE_DATA,
              xpc_data_get_length(payload) <= SessionWire.maxBytes else { throw SessionError.invalid }
        let size = xpc_data_get_length(payload)
        if size == 0 { return Data() }
        let pointer: UnsafeRawPointer? = xpc_data_get_bytes_ptr(payload)
        guard let bytes = pointer else { throw SessionError.invalid }
        return Data(bytes: bytes, count: size)
    }
}

// A connection owner must route its events to exactly one channel and call
// invalidate on XPC errors, workspace loss and teardown. No listener installed.
final class ProviderChannel {
    private let requirement: String
    private let policy: OfflineNetworkPolicy
    private let admitted: [SessionGrant]
    private let onInvalidation: () -> Void
    private let lock = NSLock()
    private var session: ProviderSession?
    private var closed = false
    init(requirement: String, policy: OfflineNetworkPolicy, admitted: [SessionGrant],
         onInvalidation: @escaping () -> Void = {}) {
        self.requirement = requirement; self.policy = policy; self.admitted = admitted
        self.onInvalidation = onInvalidation
    }
    func handle(_ frame: xpc_object_t) throws -> xpc_object_t {
        lock.lock(); defer { lock.unlock() }
        do {
            guard !closed else { throw SessionError.closed }
            let peer = try OfflinePeer.authenticate(message: frame, pinnedRequirement: requirement, role: .controller)
            if let session {
                let response = try session.receive(SessionFrame.read(frame, expected: "command"), from: peer)
                return try SessionFrame.make("ack", response, replyingTo: frame)
            }
            guard try SessionFrame.read(frame, expected: "hello").isEmpty else { throw SessionError.invalid }
            let created = try ProviderSession(controller: peer, policy: policy, admitted: admitted, onInvalidation: onInvalidation)
            session = created
            return try SessionFrame.make("hello", JSONEncoder().encode(created.hello), replyingTo: frame)
        } catch { closed = true; session?.invalidate(); onInvalidation(); throw error }
    }
    func valid() -> Bool {
        lock.lock(); defer { lock.unlock() }
        return !closed && (session?.valid() ?? true)
    }
    func decision(token: Data, host: String, port: Int, transport: String) -> Bool {
        lock.lock(); defer { lock.unlock() }
        return !closed && (session?.decision(token: token, host: host, port: port, transport: transport) ?? false)
    }
    func invalidate() {
        lock.lock(); defer { lock.unlock() }
        closed = true; session?.invalidate(); onInvalidation()
    }
}

final class ControllerChannel {
    private let requirement: String
    private let grants: [SessionGrant]
    private let lock = NSLock()
    private var session: ControllerSession?
    private var closed = false
    init(requirement: String, grants: [SessionGrant]) { self.requirement = requirement; self.grants = grants }
    func acceptHello(_ frame: xpc_object_t) throws {
        lock.lock(); defer { lock.unlock() }
        do {
            guard !closed, session == nil else { throw SessionError.closed }
            let peer = try OfflinePeer.authenticate(message: frame, pinnedRequirement: requirement, role: .provider)
            let hello = try SessionWire.decode(SessionHello.self, SessionFrame.read(frame, expected: "hello"))
            session = try ControllerSession(provider: peer, hello: hello, grants: grants)
        } catch { closed = true; session?.invalidate(); throw error }
    }
    func command(_ operation: SessionCommand.Operation, lifetime: UInt64) throws -> xpc_object_t {
        lock.lock(); defer { lock.unlock() }
        do {
            guard !closed, let session else { throw SessionError.closed }
            return try SessionFrame.make("command", session.command(operation, lifetime: lifetime))
        } catch { closed = true; session?.invalidate(); throw error }
    }
    func acceptAck(_ frame: xpc_object_t) throws {
        lock.lock(); defer { lock.unlock() }
        do {
            guard !closed, let session else { throw SessionError.closed }
            let peer = try OfflinePeer.authenticate(message: frame, pinnedRequirement: requirement, role: .provider)
            try session.acknowledge(SessionFrame.read(frame, expected: "ack"), from: peer)
        } catch { closed = true; session?.invalidate(); throw error }
    }
    func invalidate() {
        lock.lock(); defer { lock.unlock() }
        closed = true; session?.invalidate()
    }
}
