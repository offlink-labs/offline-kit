import Foundation
import Security
import Darwin

// Own the unreaped child from spawn until teardown. A caller-supplied PID can
// never enter this broker. Retaining the child prevents PID reuse before kill.
final class AdmittedProcess {
    let token: Data
    let role: String
    private let pid: pid_t
    private let requirement: String
    private let lock = NSLock()
    private var reaped = false

    private init(pid: pid_t, token: Data, role: String, requirement: String) {
        self.pid = pid; self.token = token; self.role = role; self.requirement = requirement
    }

    private static func auditToken(_ pid: pid_t) throws -> Data {
        var port: mach_port_name_t = 0
        guard task_name_for_pid(mach_task_self_, pid, &port) == KERN_SUCCESS else {
            throw SessionError.unauthorized
        }
        defer { mach_port_deallocate(mach_task_self_, port) }
        var token = audit_token_t()
        var count = mach_msg_type_number_t(MemoryLayout<audit_token_t>.size / MemoryLayout<integer_t>.size)
        let result = withUnsafeMutablePointer(to: &token) { pointer in
            pointer.withMemoryRebound(to: integer_t.self, capacity: Int(count)) {
                task_info(port, task_flavor_t(TASK_AUDIT_TOKEN), $0, &count)
            }
        }
        guard result == KERN_SUCCESS, count == 8 else { throw SessionError.unauthorized }
        return withUnsafeBytes(of: token) { Data($0) }
    }

    static func verify(token: Data, requirement: String) -> Bool {
        guard token.count == 32, !requirement.isEmpty else { return false }
        var code: SecCode?; var rule: SecRequirement?
        let attributes = [kSecGuestAttributeAudit as String: token] as CFDictionary
        return SecRequirementCreateWithString(requirement as CFString, [], &rule) == errSecSuccess
            && SecCodeCopyGuestWithAttributes(nil, attributes, [], &code) == errSecSuccess
            && code != nil && rule != nil && SecCodeCheckValidity(code!, [], rule!) == errSecSuccess
    }

    static func spawnSuspended(executable: String, arguments: [String], role: String,
                               requirement: String) throws -> AdmittedProcess {
        guard ["browser", "backend", "model"].contains(role), executable.hasPrefix("/"),
              !executable.utf8.contains(0), !requirement.isEmpty,
              arguments.count <= 128, arguments.allSatisfy({ !$0.utf8.contains(0) }),
              arguments.reduce(0, { $0 + $1.utf8.count }) <= 65_536 else { throw SessionError.invalid }
        var attribute: posix_spawnattr_t?
        guard posix_spawnattr_init(&attribute) == 0 else { throw SessionError.invalid }
        defer { posix_spawnattr_destroy(&attribute) }
        // No shell, inherited environment or open parent descriptors.
        // The child retains the host process's OS credentials.
        guard posix_spawnattr_setflags(&attribute, Int16(POSIX_SPAWN_START_SUSPENDED | POSIX_SPAWN_CLOEXEC_DEFAULT)) == 0 else {
            throw SessionError.invalid
        }
        let argv = ([executable] + arguments).map { strdup($0) } + [nil]
        defer { for pointer in argv { free(pointer) } }
        guard argv.dropLast().allSatisfy({ $0 != nil }) else { throw SessionError.invalid }
        var environment: [UnsafeMutablePointer<CChar>?] = [nil]
        var child: pid_t = 0
        let result = argv.withUnsafeBufferPointer { args in
            environment.withUnsafeMutableBufferPointer { env in
                posix_spawn(&child, executable, nil, &attribute, args.baseAddress!, env.baseAddress!)
            }
        }
        guard result == 0 else { throw SessionError.invalid }
        do {
            let token = try auditToken(child)
            guard verify(token: token, requirement: requirement), try auditToken(child) == token else {
                throw SessionError.unauthorized
            }
            return AdmittedProcess(pid: child, token: token, role: role, requirement: requirement)
        } catch {
            kill(child, SIGKILL)
            var status: Int32 = 0
            while waitpid(child, &status, 0) < 0 && errno == EINTR {}
            throw error
        }
    }

    func valid() -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard !reaped else { return false }
        // Check full audit identity and current code, not merely a live PID.
        return (try? Self.auditToken(pid)) == token && Self.verify(token: token, requirement: requirement)
    }

    func stop() {
        lock.lock(); defer { lock.unlock() }
        guard !reaped else { return }
        kill(pid, SIGKILL)
        var status: Int32 = 0
        while waitpid(pid, &status, 0) < 0 && errno == EINTR {}
        reaped = true
    }
    deinit { stop() }

    // The production broker cannot resume a child while activation is gated.
    #if OFFLINK_PROTOCOL_FIXTURES
    func resumeFixture() throws {
        lock.lock(); defer { lock.unlock() }
        guard !reaped, (try? Self.auditToken(pid)) == token, kill(pid, SIGCONT) == 0 else {
            throw SessionError.closed
        }
    }
    #endif
}

final class ProcessAdmission {
    private let lock = NSLock()
    private var processes: [AdmittedProcess] = []
    private var sealed = false
    private var closed = false

    func launch(executable: String, arguments: [String], role: String, requirement: String) throws -> Data {
        lock.lock(); defer { lock.unlock() }
        guard !closed, !sealed, processes.count < 64 else { throw SessionError.closed }
        do {
            let child = try AdmittedProcess.spawnSuspended(executable: executable, arguments: arguments,
                                                           role: role, requirement: requirement)
            processes.append(child)
            return child.token
        } catch {
            closed = true
            for child in processes { child.stop() }
            processes.removeAll()
            throw error
        }
    }

    func seal(bindings: [String: [String: Int]]) throws -> [SessionGrant] {
        lock.lock(); defer { lock.unlock() }
        guard !closed, !sealed, !processes.isEmpty, processes.allSatisfy({ $0.valid() }),
              Set(bindings.keys) == Set(processes.map { $0.role }) else { throw SessionError.invalid }
        sealed = true
        return bindings.keys.sorted().map { role in
            SessionGrant(role: role, tokens: processes.filter { $0.role == role }.map { $0.token }, bindings: bindings[role]!)
        }
    }

    func valid() -> Bool {
        lock.lock(); defer { lock.unlock() }
        return !closed && sealed && !processes.isEmpty && processes.allSatisfy { $0.valid() }
    }

    func stop() {
        lock.lock(); defer { lock.unlock() }
        closed = true
        for child in processes { child.stop() }
        processes.removeAll()
    }
    deinit { stop() }
}
