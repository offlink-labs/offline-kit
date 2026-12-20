import Foundation
import XPC
import Darwin

// Retain every managed flow until both directions complete or the session ends.
// No payload bytes are retained. Revoke callbacks must issue terminal drops.
final class ManagedFlows {
    private struct Entry {
        let generation = UUID()
        let token: Data; let host: String; let port: Int; let transport: String
        let drop: () -> Void
    }
    private let lock = NSLock()
    private var entries: [UUID: Entry] = [:]
    private var closed = false
    private let capacity: Int
    init(capacity: Int = 4096) { self.capacity = capacity }

    func open(id: UUID, token: Data, host: String, port: Int, transport: String,
              permits: (Data, String, Int, String) -> Bool, drop: @escaping () -> Void) -> Bool {
        // Decision callbacks can invalidate this registry. Never call under lock.
        guard permits(token, host, port, transport) else { return false }
        lock.lock()
        guard !closed else { lock.unlock(); return false }
        guard entries[id] == nil, entries.count < capacity else {
            lock.unlock(); invalidate(); return false
        }
        entries[id] = Entry(token: token, host: host, port: port, transport: transport, drop: drop)
        lock.unlock()
        return true
    }

    func permitsData(id: UUID, permits: (Data, String, Int, String) -> Bool) -> Bool {
        lock.lock(); let entry = closed ? nil : entries[id]; lock.unlock()
        guard let entry else { return false }
        let allowed = permits(entry.token, entry.host, entry.port, entry.transport)
        lock.lock()
        let stillPresent = !closed && entries[id]?.generation == entry.generation
        let removed = !allowed && stillPresent ? entries.removeValue(forKey: id) : nil
        lock.unlock()
        removed?.drop()
        return allowed && stillPresent
    }

    func finished(id: UUID) { lock.lock(); entries.removeValue(forKey: id); lock.unlock() }
    func invalidate() {
        lock.lock()
        closed = true
        let callbacks = entries.values.map { $0.drop }; entries.removeAll()
        lock.unlock()
        for drop in callbacks { drop() }
    }
    deinit { invalidate() }
}

// Owns the prepared broker, authenticated channel, lease monitor and flow table.
// No listener is installed here. The activation path remains unavailable.
final class NativeSessionLifecycle {
    let grants: [SessionGrant]
    let enforcementReady = false
    private let admission: ProcessAdmission
    private let channel: ProviderChannel
    private let flows = ManagedFlows()
    private let lock = NSRecursiveLock()
    private var closed = false
    private var handshaken = false
    private let created = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)
    private var lastTime: UInt64
    private var timer: DispatchSourceTimer?

    init(admission: ProcessAdmission, bindings: [String: [String: Int]],
         policy: OfflineNetworkPolicy, controllerRequirement: String) throws {
        self.admission = admission
        lastTime = created
        do {
            guard !controllerRequirement.isEmpty else { throw SessionError.unauthorized }
            grants = try admission.seal(bindings: bindings)
            try ProviderSession.validateAdmission(policy: policy, admitted: grants)
            let table = flows
            channel = ProviderChannel(requirement: controllerRequirement, policy: policy, admitted: grants,
                                      onInvalidation: { table.invalidate() })
        } catch { admission.stop(); throw error }
        let timer = DispatchSource.makeTimerSource(queue: DispatchQueue(label: "org.offlink.session-watchdog"))
        timer.schedule(deadline: .now(), repeating: .milliseconds(100))
        timer.setEventHandler { [weak self] in self?.poll() }
        self.timer = timer
        timer.resume()
    }

    private func healthy() -> Bool {
        let now = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)
        guard !closed, now >= lastTime, now >= created,
              handshaken || now - created < SessionWire.maxLifetime,
              admission.valid(), channel.valid() else { stop(); return false }
        lastTime = now
        return true
    }
    func poll() { lock.lock(); defer { lock.unlock() }; _ = healthy() }

    func handle(_ frame: xpc_object_t) throws -> xpc_object_t {
        lock.lock(); defer { lock.unlock() }
        guard healthy() else { throw SessionError.closed }
        do {
            let reply = try channel.handle(frame)
            handshaken = true
            _ = healthy() // revoke closes flows and owned children before returning its acknowledgement.
            return reply
        } catch { stop(); throw error }
    }

    func openFlow(id: UUID, token: Data, host: String, port: Int, transport: String,
                  drop: @escaping () -> Void) -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard healthy() else { return false }
        return flows.open(id: id, token: token, host: host, port: port, transport: transport,
                          permits: channel.decision, drop: drop)
    }
    func permitsData(id: UUID) -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard healthy() else { return false }
        return flows.permitsData(id: id, permits: channel.decision)
    }
    func finished(id: UUID) { lock.lock(); defer { lock.unlock() }; flows.finished(id: id) }

    // Route controller interruption/invalidation, workspace loss and provider stop
    // here. Close flow state before terminating owned children.
    func stop() {
        lock.lock(); defer { lock.unlock() }
        guard !closed else { return }
        closed = true
        timer?.cancel(); timer = nil
        flows.invalidate()
        channel.invalidate()
        admission.stop()
    }
    deinit { stop() }
}

// The prepared provider owns this adapter for the full connection lifetime.
// Every error event tears down the entire session, including interrupted peers.
final class NativeProviderConnection {
    private let connection: xpc_connection_t
    private let lifecycle: NativeSessionLifecycle
    private let lock = NSRecursiveLock()
    private var closed = false
    #if OFFLINK_PROTOCOL_FIXTURES
    var afterMessage: (() -> Void)?
    #endif

    init(connection: xpc_connection_t, lifecycle: NativeSessionLifecycle) throws {
        guard xpc_get_type(connection) == XPC_TYPE_CONNECTION else { lifecycle.stop(); throw SessionError.invalid }
        self.connection = connection; self.lifecycle = lifecycle
        xpc_connection_set_event_handler(connection) { [weak self] frame in self?.receive(frame) }
        xpc_connection_resume(connection)
    }
    private func receive(_ frame: xpc_object_t) {
        lock.lock(); defer { lock.unlock() }
        guard !closed else { return }
        guard xpc_get_type(frame) != XPC_TYPE_ERROR else { stop(); return }
        do {
            let reply = try lifecycle.handle(frame)
            xpc_connection_send_message(connection, reply)
            #if OFFLINK_PROTOCOL_FIXTURES
            afterMessage?()
            #endif
        } catch { stop() }
    }
    func stop() {
        lock.lock(); defer { lock.unlock() }
        guard !closed else { return }
        closed = true
        lifecycle.stop()
        xpc_connection_cancel(connection)
    }
    deinit { stop() }
}
