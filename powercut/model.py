"""Parse an op log and enumerate crash states.

The recorder (target/pc_io.h) logs every durability-relevant file operation an app makes.
A power cut can happen at any moment. Two things decide what survives:
  * ordering: operations the app has not yet reached are simply absent (a prefix);
  * the write-back cache: a write that was issued but not fsync'd may be lost, and writes
    may reach the medium out of order.
So a crash state = a prefix of the ops, minus up to K writes that were issued but not yet
made durable (not followed by fsync/fdatasync, or by rename after a sync). K is bounded
(default 2) to keep the state space finite, which is the idea behind bounded black-box crash
testing (Mohan et al., OSDI 2018). fsync/fdatasync mark preceding writes to the same file as
durable; a directory fsync makes a rename durable.
"""
from __future__ import annotations

import itertools
import json
from dataclasses import dataclass

MAX_OPS = 200_000
MAX_PAYLOAD = 1_000_000
DURABLE = {"fsync", "fdatasync"}
WRITES = {"write", "pwrite"}
TRUNCATE = "truncate"


@dataclass(frozen=True)
class Op:
    idx: int
    op: str
    path: str
    offset: int
    length: int
    data_hex: str   # payload bytes, capped; "" if not captured

    @property
    def data(self) -> bytes:
        return bytes.fromhex(self.data_hex) if self.data_hex else b""


def parse_log(text: str) -> list[Op]:
    """One JSON object per line (tolerant: bad lines skipped)."""
    ops: list[Op] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            d = json.loads(line)
            op = Op(len(ops), str(d["op"]), str(d["path"]), int(d.get("offset", 0)),
                    int(d.get("length", 0)), str(d.get("data", "")))
        except (ValueError, KeyError, TypeError):
            continue
        if op.op in WRITES and len(op.data) > MAX_PAYLOAD:
            continue
        ops.append(op)
        if len(ops) >= MAX_OPS:
            break
    return ops


def _pending_writes(prefix: list[Op]) -> list[int]:
    """Indices in `prefix` of writes not yet made durable by a later fsync of their file."""
    synced_after: dict[str, int] = {}
    for i, o in enumerate(prefix):
        if o.op in DURABLE:
            synced_after[o.path] = i
    pending = []
    for i, o in enumerate(prefix):
        if o.op in WRITES and synced_after.get(o.path, -1) < i:
            pending.append(i)
    return pending


def crash_states(ops: list[Op], k: int = 2):
    """Yield (crash_point, dropped_indices, surviving_ops) for every bounded crash state.

    crash_point = number of ops the app had issued when power was cut.
    dropped_indices = pending writes the cache had not flushed (size 0..k).
    """
    k = max(0, min(k, 4))
    for cp in range(len(ops) + 1):
        prefix = ops[:cp]
        pending = _pending_writes(prefix)
        for drop_n in range(min(k, len(pending)) + 1):
            for dropped in itertools.combinations(pending, drop_n):
                keep = [o for o in prefix if o.idx not in set(dropped)]
                yield cp, dropped, keep


def durability_coverage(ops: list[Op], target: str) -> tuple[int, int]:
    """How many values that reached the live target were made durable.

    A value counts as 'written to target' when a write hits `target` directly, or when a
    temp file is renamed onto `target`. It counts as durable if, before the next change to
    target, there is an fsync of target (in-place case) or an fsync of the directory after
    the rename (atomic-rename case). Returns (durable_count, written_count).
    """
    written = durable = 0
    pending_live = False      # an undurable value currently sits in target
    for o in ops:
        if o.op in WRITES and o.path == target:
            if pending_live:
                pass
            written += 1
            pending_live = True
        elif o.op == "rename" and _dst(o) == target:
            written += 1
            pending_live = True
        elif o.op in DURABLE and pending_live:
            if o.path == target or o.op in DURABLE and o.path in (".", "/"):
                durable += 1
                pending_live = False
    return durable, written


def _dst(o: Op) -> str:
    return o.data.decode("utf-8", "replace") if o.data_hex else o.path
