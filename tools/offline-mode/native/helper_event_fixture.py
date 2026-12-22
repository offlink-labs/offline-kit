"""Disposable process-event admission model. Never used by the application."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessIdentity:
    token: bytes
    parent: bytes
    code_id: str


class HelperEventFixture:
    """Model the roster decision before an entitled event source is connected."""

    def __init__(self, root: bytes, code_id: str, revoke):
        if len(root) != 32 or not code_id:
            raise ValueError('invalid root')
        self.roster = {root}
        self.pending = set()
        self.root = root
        self.code_id = code_id
        self.revoke = revoke
        self.closed = False
        self.last_sequence = 0
        self.limit = 64

    def stop(self):
        if not self.closed:
            self.closed = True
            self.roster.clear()
            self.pending.clear()
            self.revoke()

    def created(self, sequence: int, child: ProcessIdentity, signature_ok: bool):
        if self.closed:
            return False
        if (sequence != self.last_sequence + 1 or len(child.token) != 32
                or len(child.parent) != 32 or child.token in self.roster or child.token in self.pending
                or child.parent not in self.roster or child.code_id != self.code_id
                or not signature_ok or len(self.roster) + len(self.pending) >= self.limit):
            self.stop()
            return False
        self.last_sequence = sequence
        self.pending.add(child.token)
        return True

    def provider_acknowledged(self, token: bytes):
        if self.closed or token not in self.pending:
            return False
        self.pending.remove(token)
        self.roster.add(token)
        return True

    def exited(self, sequence: int, token: bytes):
        if self.closed:
            return False
        if sequence != self.last_sequence + 1 or token not in self.roster | self.pending:
            self.stop()
            return False
        # No per-token flow revocation exists. Tear down every retained flow.
        self.stop()
        return False

    def source_lost(self):
        self.stop()

    def flow_allowed(self, token: bytes):
        return not self.closed and token in self.roster
