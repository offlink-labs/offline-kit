import Foundation

func token(_ n: UInt8) -> Data { Data(repeating: n, count: 32) }
var drops = 0
func make(_ capacity: Int = 64) throws -> HelperAdmission {
    try HelperAdmission(root: token(1), requirement: "browser", capacity: capacity,
        verify: { identity, requirement in identity.count == 32 && identity != token(9) && requirement == "browser" },
        onFailure: { drops += 1 })
}
func event(_ seq: UInt64, _ parent: UInt8 = 1, _ child: UInt8 = 2, _ code: String = "browser") -> HelperProcessEvent {
    HelperProcessEvent(sequence: seq, parent: token(parent), child: token(child), codeRequirement: code)
}
func check(_ value: Bool, _ label: String) { precondition(value, label) }
let normal = try make()
check(normal.observe(event(1)), "observe signed child")
check(!normal.eligible(token(2)), "pending is denied")
check(normal.providerAcknowledged(token(2)), "acknowledged")
check(normal.eligible(token(2)), "confirmed eligible")
check(!normal.exited(sequence: 2, token: token(2)), "exit closes session")
check(normal.isClosed && !normal.eligible(token(2)), "exited denied")
check(!normal.providerAcknowledged(token(2)), "stale ack denied")
for invalid in [event(2), event(1, 8), event(1, 1, 9), event(1, 1, 2, "wrong")] {
    let m = try make(); let before = drops
    check(!m.observe(invalid), "invalid event refused")
    check(m.isClosed && !m.eligible(token(1)) && drops == before + 1, "fail closed")
    m.stop(); check(drops == before + 1, "one callback")
}
let lost = try make(); let beforeLost = drops
lost.sourceLost(); check(lost.isClosed && drops == beforeLost + 1, "source loss revokes")
let overflow = try make(1); check(!overflow.observe(event(1)) && overflow.isClosed, "overflow revokes")
let rootExit = try make(); check(!rootExit.exited(sequence: 1, token: token(1)) && rootExit.isClosed, "root exit revokes")
let pendingExit = try make(); check(pendingExit.observe(event(1)), "observe")
check(!pendingExit.exited(sequence: 2, token: token(2)) && pendingExit.isClosed, "pending exit closes session")
check(!pendingExit.providerAcknowledged(token(2)), "late provider ack denied")
let unknownExit = try make(); check(!unknownExit.exited(sequence: 1, token: token(3)) && unknownExit.isClosed, "unknown exit revokes")
print("Native helper admission fixture passed; no event source, provider or launcher is connected.")
