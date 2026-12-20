import Foundation
import Security
import XPC
import Darwin

// No listener or activation path is installed. Authenticate each received XPC
// message using its OS-associated sender, never identity fields in its payload.
struct OfflinePeer: Equatable {
    enum Role { case controller, provider }
    let role: Role
    private let connection: xpc_connection_t?
    private let fixtureIdentity: UInt8?
    private init(role: Role, connection: xpc_connection_t?, fixtureIdentity: UInt8? = nil) {
        self.role = role; self.connection = connection; self.fixtureIdentity = fixtureIdentity
    }
    static func == (left: OfflinePeer, right: OfflinePeer) -> Bool {
        guard left.role == right.role else { return false }
        if let a = left.connection, let b = right.connection { return a === b }
        return left.fixtureIdentity != nil && left.fixtureIdentity == right.fixtureIdentity
    }

    // pinnedRequirement is trusted local configuration, absent until enrollment.
    static func authenticate(message: xpc_object_t,
                             pinnedRequirement: String, role: Role) throws -> OfflinePeer {
        guard !pinnedRequirement.isEmpty, xpc_get_type(message) == XPC_TYPE_DICTIONARY,
              let connection = xpc_dictionary_get_remote_connection(message) else {
            throw SessionError.unauthorized
        }
        var requirement: SecRequirement?
        var code: SecCode?
        guard SecRequirementCreateWithString(pinnedRequirement as CFString, [], &requirement) == errSecSuccess,
              let requirement,
              SecCodeCreateWithXPCMessage(message, [], &code) == errSecSuccess,
              let code, SecCodeCheckValidity(code, [], requirement) == errSecSuccess else {
            throw SessionError.unauthorized
        }
        return OfflinePeer(role: role, connection: connection)
    }

    #if OFFLINK_PROTOCOL_FIXTURES
    static func fixture(_ role: Role, _ byte: UInt8) -> OfflinePeer {
        OfflinePeer(role: role, connection: nil, fixtureIdentity: byte)
    }
    #endif
}

enum SessionError: Error { case unauthorized, invalid, closed }

struct SessionGrant: Codable, Equatable {
    let role: String
    let tokens: [Data]
    let bindings: [String: Int]
}

struct SessionHello: Codable, Equatable {
    let version: Int
    let epoch: UUID
    let session: UUID
    let policy: String
}

struct SessionCommand: Codable, Equatable {
    enum Operation: String, Codable { case prepare, renew, revoke }
    let hello: SessionHello
    let sequence: UInt64
    let operation: Operation
    let grants: [SessionGrant]
    let lifetime: UInt64
}

struct SessionAcknowledgement: Codable, Equatable {
    let command: SessionCommand
    // This acknowledgement is deliberately not an enforcement-ready signal.
    let enforcementReady: Bool
}

enum SessionWire {
    static let maxBytes = 65_536
    static let maxLifetime: UInt64 = 5_000_000_000
    static func decode<T: Decodable>(_ type: T.Type, _ bytes: Data) throws -> T {
        guard !bytes.isEmpty, bytes.count <= maxBytes else { throw SessionError.invalid }
        return try JSONDecoder().decode(type, from: bytes)
    }
}

// A single session per connection. All mutable state is serialized under lock.
// admitted is a frozen local broker snapshot, never a controller request roster.
final class ProviderSession {
    let hello: SessionHello
    private let controller: OfflinePeer
    private let onInvalidation: () -> Void
    private let admitted: [SessionGrant]
    private let policy: OfflineNetworkPolicy
    private let clock: () -> UInt64
    private let lock = NSLock()
    private var lastTime: UInt64
    private var deadline: UInt64
    private var sequence: UInt64 = 0
    private var prepared = false
    private var closed = false

    init(controller: OfflinePeer, policy: OfflineNetworkPolicy, admitted: [SessionGrant],
         clock: @escaping () -> UInt64 = { clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW) },
         onInvalidation: @escaping () -> Void = {}) throws {
        guard controller.role == .controller else { throw SessionError.unauthorized }
        try Self.validateAdmission(policy: policy, admitted: admitted)
        self.onInvalidation = onInvalidation
        self.controller = controller; self.policy = policy; self.admitted = admitted
        self.clock = clock
        let now = clock()
        guard now <= UInt64.max - SessionWire.maxLifetime else { throw SessionError.invalid }
        lastTime = now; deadline = now + SessionWire.maxLifetime
        hello = SessionHello(version: 1, epoch: UUID(), session: UUID(), policy: policy.id)
    }

    static func validateAdmission(policy: OfflineNetworkPolicy, admitted: [SessionGrant]) throws {
        guard policy.schema == 1, policy.id == "offline-local-v1",
              !admitted.isEmpty, admitted.count <= 3 else { throw SessionError.invalid }
        var roles = Set<String>(); var tokens = Set<Data>(); var ports = Set<Int>()
        for grant in admitted {
            guard roles.insert(grant.role).inserted,
                  let names = policy.network.roles[grant.role],
                  Set(grant.bindings.keys) == Set(names), !grant.tokens.isEmpty,
                  grant.tokens.count <= 64 else { throw SessionError.invalid }
            for token in grant.tokens {
                guard token.count == 32, tokens.insert(token).inserted else { throw SessionError.invalid }
            }
            for port in grant.bindings.values {
                guard (1...65535).contains(port), ports.insert(port).inserted else { throw SessionError.invalid }
            }
        }
    }

    private func unlockAndNotify() {
        let notify = closed
        lock.unlock()
        if notify { onInvalidation() }
    }

    func valid() -> Bool {
        lock.lock(); defer { unlockAndNotify() }
        return (try? checkTime()) != nil
    }

    private func checkTime() throws -> UInt64 {
        let now = clock()
        guard !closed, now >= lastTime, now < deadline else {
            closed = true; prepared = false; throw SessionError.closed
        }
        lastTime = now
        return now
    }

    func receive(_ bytes: Data, from peer: OfflinePeer) throws -> Data {
        lock.lock(); defer { unlockAndNotify() }
        do {
            let now = try checkTime()
            guard peer == controller else { throw SessionError.unauthorized }
            let command = try SessionWire.decode(SessionCommand.self, bytes)
            guard command.hello == hello, sequence < UInt64.max,
                  command.sequence == sequence + 1, command.grants == admitted else { throw SessionError.invalid }
            if command.operation == .revoke {
                guard command.lifetime == 0 else { throw SessionError.invalid }
                closed = true; prepared = false
            } else {
                guard (command.operation == .prepare && !prepared && sequence == 0)
                        || (command.operation == .renew && prepared),
                      command.lifetime > 0, command.lifetime <= SessionWire.maxLifetime,
                      now <= UInt64.max - command.lifetime else { throw SessionError.invalid }
                deadline = now + command.lifetime; prepared = true
            }
            sequence = command.sequence
            return try JSONEncoder().encode(SessionAcknowledgement(command: command, enforcementReady: false))
        } catch {
            closed = true; prepared = false
            throw error
        }
    }

    // Used by the gated lifecycle for new and existing managed flows.
    func decision(token: Data, host: String, port: Int, transport: String) -> Bool {
        lock.lock(); defer { unlockAndNotify() }
        guard (try? checkTime()) != nil, prepared else { return false }
        return admitted.contains { grant in
            grant.tokens.contains(token) && policy.permits(role: grant.role, host: host,
                port: port, transport: transport, bindings: grant.bindings)
        }
    }

    // Transport interruption, invalidation, workspace loss and explicit stop
    // must call this. A new connection requires a fresh ProviderSession.
    func invalidate() {
        lock.lock(); defer { unlockAndNotify() }
        closed = true; prepared = false
    }
}

// Controller accepts one outstanding command and checks the complete echo,
// authenticated provider identity and a conservative local response deadline.
final class ControllerSession {
    private let provider: OfflinePeer
    private let hello: SessionHello
    private let grants: [SessionGrant]
    private let clock: () -> UInt64
    private let lock = NSLock()
    private var pending: SessionCommand?
    private var pendingDeadline: UInt64 = 0
    private var sequence: UInt64 = 0
    private var deadline: UInt64
    private var lastTime: UInt64
    private var closed = false

    init(provider: OfflinePeer, hello: SessionHello, grants: [SessionGrant],
         clock: @escaping () -> UInt64 = { clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW) }) throws {
        guard provider.role == .provider, hello.version == 1, hello.policy == "offline-local-v1" else {
            throw SessionError.unauthorized
        }
        self.provider = provider; self.hello = hello; self.grants = grants; self.clock = clock
        let now = clock()
        guard now <= UInt64.max - SessionWire.maxLifetime else { throw SessionError.invalid }
        lastTime = now; deadline = now + SessionWire.maxLifetime
    }

    private func checkTime() throws -> UInt64 {
        let now = clock()
        guard !closed, now >= lastTime, now < deadline else { throw SessionError.closed }
        lastTime = now; return now
    }

    func command(_ operation: SessionCommand.Operation, lifetime: UInt64) throws -> Data {
        lock.lock(); defer { lock.unlock() }
        do {
            let now = try checkTime()
            guard pending == nil, sequence < UInt64.max,
                  (operation == .revoke ? lifetime == 0 : lifetime > 0 && lifetime <= SessionWire.maxLifetime),
                  operation == .revoke || (sequence == 0 ? operation == .prepare : operation == .renew)
            else { throw SessionError.invalid }
            let duration = operation == .revoke ? SessionWire.maxLifetime : lifetime
            guard now <= UInt64.max - duration else { throw SessionError.invalid }
            // Do not extend the old deadline until the renewal is acknowledged.
            let next = SessionCommand(hello: hello, sequence: sequence + 1,
                                      operation: operation, grants: grants, lifetime: lifetime)
            pending = next
            pendingDeadline = now + duration
            deadline = min(deadline, now + duration)
            return try JSONEncoder().encode(next)
        } catch { closed = true; pending = nil; throw error }
    }

    func acknowledge(_ bytes: Data, from peer: OfflinePeer) throws {
        lock.lock(); defer { lock.unlock() }
        do {
            _ = try checkTime()
            let ack = try SessionWire.decode(SessionAcknowledgement.self, bytes)
            guard peer == provider, let pending, ack.command == pending, !ack.enforcementReady else {
                throw SessionError.unauthorized
            }
            sequence = pending.sequence
            deadline = pendingDeadline
            if pending.operation == .revoke { closed = true }
            self.pending = nil
        } catch { closed = true; pending = nil; throw error }
    }

    func invalidate() {
        lock.lock(); defer { lock.unlock() }
        closed = true; pending = nil
    }
}
