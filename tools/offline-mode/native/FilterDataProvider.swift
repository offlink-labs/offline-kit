import Foundation
import NetworkExtension
import Network
import XPC
import Darwin

// Prepared-session integration only. No entitlement, listener, installation or
// activation path is supplied. Unknown flows stay denied; no app-wide bypass.
final class OfflineFilterDataProvider: NEFilterDataProvider {
    private let stateLock = NSRecursiveLock()
    private var lifecycle: NativeSessionLifecycle?
    private var controllerConnection: NativeProviderConnection?
    private var completed: [UUID: Set<Int>] = [:]
    private let revocations = DispatchQueue(label: "org.offlink.flow-revocations")

    override func startFilter(completionHandler: @escaping (Error?) -> Void) {
        stopPreparedSession()
        completionHandler(NSError(domain: "OFFLINK.NativeFilter", code: 1,
            userInfo: [NSLocalizedDescriptionKey: "Native Offline Mode enrollment is disabled."]))
    }

    // Only a locally constructed, verified admission broker can prepare state.
    // This never applies settings or enables the NetworkExtension.
    func prepareSession(admission: ProcessAdmission, bindings: [String: [String: Int]],
                        policy: OfflineNetworkPolicy, controllerRequirement: String) throws {
        stateLock.lock(); defer { stateLock.unlock() }
        guard lifecycle == nil else { admission.stop(); throw SessionError.closed }
        lifecycle = try NativeSessionLifecycle(admission: admission, bindings: bindings,
                                               policy: policy, controllerRequirement: controllerRequirement)
    }

    func attachControllerConnection(_ connection: xpc_connection_t) throws {
        stateLock.lock(); defer { stateLock.unlock() }
        guard let lifecycle, controllerConnection == nil else { throw SessionError.closed }
        controllerConnection = try NativeProviderConnection(connection: connection, lifecycle: lifecycle)
    }
    func stopPreparedSession() {
        stateLock.lock(); defer { stateLock.unlock() }
        controllerConnection?.stop(); controllerConnection = nil
        lifecycle?.stop(); lifecycle = nil; completed.removeAll()
    }
    override func stopFilter(with reason: NEProviderStopReason, completionHandler: @escaping () -> Void) {
        stopPreparedSession(); completionHandler()
    }
    // The connection owner must call this on interruption, not just invalidation.
    func controllerDisconnected() { stopPreparedSession() }
    func workspaceLost() { stopPreparedSession() }

    override func handleNewFlow(_ flow: NEFilterFlow) -> NEFilterNewFlowVerdict {
        stateLock.lock(); defer { stateLock.unlock() }
        guard let lifecycle, let socket = flow as? NEFilterSocketFlow,
              socket.socketProtocol == IPPROTO_TCP, let token = socket.sourceProcessAuditToken else { return .drop() }
        let host: String; let port: Int
        if #available(macOS 15.0, *) {
            guard let remote = socket.remoteFlowEndpoint,
                  case let .hostPort(.ipv4(address), endpointPort) = remote else { return .drop() }
            host = String(describing: address); port = Int(endpointPort.rawValue)
        } else {
            guard let remote = socket.remoteEndpoint as? NWHostEndpoint,
                  let number = Int(remote.port) else { return .drop() }
            host = remote.hostname; port = number
        }
        guard lifecycle.openFlow(id: flow.identifier, token: token, host: host, port: port, transport: "tcp",
                                 drop: { [weak self] in
            // update is documented for use outside a provider callback.
            self?.revocations.async { [weak self] in self?.update(socket, using: .drop(), for: .any) }
        }) else { return .drop() }
        // Never allow the whole flow: every delivered chunk needs a fresh check.
        return .filterDataVerdict(withFilterInbound: true, peekInboundBytes: 1,
                                  filterOutbound: true, peekOutboundBytes: 1)
    }

    private func dataVerdict(_ flow: NEFilterFlow, count: Int) -> NEFilterDataVerdict {
        stateLock.lock(); defer { stateLock.unlock() }
        guard count >= 0, lifecycle?.permitsData(id: flow.identifier) == true else { return .drop() }
        return .init(passBytes: count, peekBytes: 1)
    }
    override func handleInboundData(from flow: NEFilterFlow, readBytesStartOffset offset: Int,
                                    readBytes: Data) -> NEFilterDataVerdict { dataVerdict(flow, count: readBytes.count) }
    override func handleOutboundData(from flow: NEFilterFlow, readBytesStartOffset offset: Int,
                                     readBytes: Data) -> NEFilterDataVerdict { dataVerdict(flow, count: readBytes.count) }
    private func finish(_ flow: NEFilterFlow, direction: Int) -> NEFilterDataVerdict {
        stateLock.lock(); defer { stateLock.unlock() }
        guard lifecycle?.permitsData(id: flow.identifier) == true else { return .drop() }
        completed[flow.identifier, default: []].insert(direction)
        if completed[flow.identifier]?.count == 2 {
            lifecycle?.finished(id: flow.identifier); completed.removeValue(forKey: flow.identifier)
        }
        return .init(passBytes: 0, peekBytes: 0)
    }
    override func handleInboundDataComplete(for flow: NEFilterFlow) -> NEFilterDataVerdict { finish(flow, direction: 0) }
    override func handleOutboundDataComplete(for flow: NEFilterFlow) -> NEFilterDataVerdict { finish(flow, direction: 1) }
}
