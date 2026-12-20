import Foundation
import NetworkExtension
import Network
import Darwin

// Integration scaffold only. No entitlements, installation, activation, filter
// settings or IPC admission path ship in this slice. Keep startFilter closed
// until controller identity, full child coverage and lease revocation are wired.
final class OfflineFilterDataProvider: NEFilterDataProvider {
    override func startFilter(completionHandler: @escaping (Error?) -> Void) {
        completionHandler(NSError(domain: "OFFLINK.NativeFilter", code: 1,
            userInfo: [NSLocalizedDescriptionKey: "Native Offline Mode enrollment is disabled."]))
    }

    override func handleNewFlow(_ flow: NEFilterFlow) -> NEFilterNewFlowVerdict {
        return .drop()
    }

    // Called only for a positively attributed managed flow by the future broker.
    // This method is not an admission mechanism and never enables the provider.
    func verdictForManagedFlow(_ flow: NEFilterFlow, policy: OfflineNetworkPolicy,
                               lease: OfflineSessionLease) -> NEFilterNewFlowVerdict {
        guard let socket = flow as? NEFilterSocketFlow,
              socket.socketProtocol == IPPROTO_TCP else { return .drop() }
        let host: String
        let port: Int
        if #available(macOS 15.0, *) {
            guard let remote = socket.remoteFlowEndpoint,
                  case let .hostPort(.ipv4(address), endpointPort) = remote else { return .drop() }
            host = String(describing: address)
            port = Int(endpointPort.rawValue)
        } else {
            guard let remote = socket.remoteEndpoint as? NWHostEndpoint,
                  let number = Int(remote.port) else { return .drop() }
            host = remote.hostname
            port = number
        }
        guard lease.permits(policy: policy, token: flow.sourceProcessAuditToken,
                            host: host, port: port, transport: "tcp",
                            now: clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW)) else { return .drop() }
        return .allow()
    }
}
