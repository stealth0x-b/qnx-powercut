"""Materialize a crash state in a temp dir and judge it with a checker."""
from __future__ import annotations

import csv
import io
import json
import subprocess
from pathlib import Path

from .model import TRUNCATE, WRITES, Op
from .security import SecurityError, Workspace, safe_child_env


def materialize(ops: list[Op], out_dir: Path) -> None:
    """Apply the surviving ops to build the files as they would be after the crash."""
    files: dict[str, bytearray] = {}
    for o in ops:
        if o.op == "open":
            files.setdefault(o.path, bytearray())
        elif o.op == TRUNCATE:
            files[o.path] = bytearray()
        elif o.op in WRITES:
            buf = files.setdefault(o.path, bytearray())
            end = o.offset + len(o.data)
            if end > len(buf):
                buf.extend(b"\x00" * (end - len(buf)))
            buf[o.offset:end] = o.data
        elif o.op == "rename":
            src, dst = o.path, _rename_target(o)
            if src in files:
                files[dst] = files.pop(src)
        elif o.op == "unlink":
            files.pop(o.path, None)
    for name, data in files.items():
        p = (out_dir / name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(bytes(data))


def _rename_target(o: Op) -> str:
    # rename logs the destination in data_hex as utf-8 bytes.
    return o.data.decode("utf-8", "replace") if o.data_hex else o.path


# ---- built-in checkers: return None if OK, else a short reason ----

def check_exists(d: Path, target: str) -> str | None:
    return None if (d / target).exists() else f"{target} missing"


def check_json(d: Path, target: str) -> str | None:
    p = d / target
    if not p.exists():
        return None  # absent is acceptable; a torn/invalid file is not
    if p.stat().st_size == 0:
        return f"{target} present but empty (torn write)"
    try:
        json.loads(p.read_text(encoding="utf-8"))
        return None
    except ValueError as e:
        return f"{target} not valid JSON: {e}"


def check_monotonic_csv(d: Path, target: str, col: int = 0) -> str | None:
    """Odometer-style: a one-column CSV of numbers that must never go down."""
    p = d / target
    if not p.exists():
        return None  # absent == not yet created (acceptable first-boot state)
    prev = None
    try:
        for row in csv.reader(io.StringIO(p.read_text(encoding="utf-8"))):
            if not row:
                continue
            v = float(row[col])
            if prev is not None and v < prev:
                return f"{target} went backwards: {v} < {prev}"
            prev = v
    except (ValueError, IndexError) as e:
        return f"{target} unreadable: {e}"
    return None if prev is not None else f"{target} present but empty (torn write)"


def run_external(cmd: list[str], d: Path) -> str | None:
    """User checker: argv list, run inside the crash-state dir, no shell, timeout."""
    for a in cmd:
        if not isinstance(a, str) or len(a) > 200 or "\x00" in a:
            raise SecurityError("bad checker argument")
    try:
        r = subprocess.run(cmd, cwd=str(d), env=safe_child_env(), capture_output=True,
                           text=True, timeout=30, shell=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"checker failed to run: {type(e).__name__}"
    return None if r.returncode == 0 else f"checker exit {r.returncode}: {r.stdout[-200:]} {r.stderr[-200:]}"
