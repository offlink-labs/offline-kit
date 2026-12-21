import Foundation

// A decision boundary for a future trusted process-event source. It does not
// receive OS events or grant provider access in this build. The provider must
// acknowledge a pending identity before it can become eligible for a flow.
struct HelperProcessEvent {
    let sequence: UInt64
    let parent: Data
    let child: Data
    let codeRequirement: String
}

final class HelperAdmission {
    private let lock = NSLock()
    private let root: Data
    private let requirement: String
    private let verify: (Data, String) -> Bool
    private let onFailure: () -> Void
    private let capacity: Int
    private var confirmed: Set<Data>
    private var pending: Set<Data> = []
    private var lastSequence: UInt64 = 0
    private var closed = false

    init(root: Data, requirement: String, capacity: Int = 64,
         verify: @escaping (Data, String) -> Bool, onFailure: @escaping () -> Void) throws {
        guard root.count == 32, !requirement.isEmpty, (1...64).contains(capacity),
              verify(root, requirement) else { throw SessionError.unauthorized }
        self.root = root; self.requirement = requirement; self.capacity = capacity
        self.verify = verify; self.onFailure = onFailure; confirmed = [root]
    }

    private func closeLocked() -> Bool {
        if !closed {
            closed = true; confirmed.removeAll(); pending.removeAll()
            return true
        }
        return false
    }
    func stop() {
        lock.lock(); let call = closeLocked(); lock.unlock()
        if call { onFailure() }
    }
    func sourceLost() { stop() }

    // The future source must deliver full audit identities in creation order.
    // An event gap, unsupported child or unverifiable identity closes the session.
    func observe(_ event: HelperProcessEvent) -> Bool {
        lock.lock()
        guard !closed else { lock.unlock(); return false }
        let valid = lastSequence < UInt64.max && event.sequence > 0 && event.sequence == lastSequence + 1
            && event.parent.count == 32 && event.child.count == 32
            && confirmed.contains(event.parent) && event.child != root
            && !confirmed.contains(event.child) && !pending.contains(event.child)
            && confirmed.count + pending.count < capacity
            && event.codeRequirement == requirement && verify(event.child, requirement)
        guard valid else {
            let call = closeLocked(); lock.unlock(); if call { onFailure() }; return false
        }
        lastSequence = event.sequence; pending.insert(event.child)
        lock.unlock(); return true
    }

    // Only an authenticated provider acknowledgement can call this in a future
    // integration. This class itself is not wired to that channel or any flow.
    func providerAcknowledged(_ token: Data) -> Bool {
        lock.lock(); defer { lock.unlock() }
        guard !closed, pending.remove(token) != nil else { return false }
        confirmed.insert(token)
        return true
    }

    func exited(sequence: UInt64, token: Data) -> Bool {
        lock.lock()
        guard !closed else { lock.unlock(); return false }
        guard lastSequence < UInt64.max, sequence > 0, sequence == lastSequence + 1,
              confirmed.contains(token) || pending.contains(token) else {
            let call = closeLocked(); lock.unlock(); if call { onFailure() }; return false
        }
        lastSequence = sequence
        if token == root {
            let call = closeLocked(); lock.unlock(); if call { onFailure() }; return false
        }
        confirmed.remove(token); pending.remove(token)
        lock.unlock(); return true
    }
    func eligible(_ token: Data) -> Bool {
        lock.lock(); defer { lock.unlock() }
        return !closed && confirmed.contains(token)
    }
    var isClosed: Bool { lock.lock(); defer { lock.unlock() }; return closed }
}
