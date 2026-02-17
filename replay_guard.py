# replay_guard.py
from __future__ import annotations

import time
from collections import OrderedDict
from dataclasses import dataclass

@dataclass
class ReplayDecision:
    ok: bool
    reason: str

class ReplayGuard:
    """
    Simple in-memory replay + expiry filter.
    - Drops messages with exp < now
    - Drops duplicate ids
    - Keeps only last N ids
    """
    def __init__(self, max_ids: int = 5000, max_future_skew_sec: int = 300):
        self.max_ids = max_ids
        self.max_future_skew_sec = max_future_skew_sec
        self._seen: OrderedDict[bytes, int] = OrderedDict()

    def check(self, *, msg_id: bytes, ts: int, exp: int) -> ReplayDecision:
        now = int(time.time())

        if exp < now:
            return ReplayDecision(False, "expired")

        if ts > now + self.max_future_skew_sec:
            # don’t necessarily drop forever; mark suspicious
            return ReplayDecision(False, "time-skew")

        if msg_id in self._seen:
            return ReplayDecision(False, "replay")

        self._seen[msg_id] = now
        self._seen.move_to_end(msg_id)

        while len(self._seen) > self.max_ids:
            self._seen.popitem(last=False)

        return ReplayDecision(True, "ok")
