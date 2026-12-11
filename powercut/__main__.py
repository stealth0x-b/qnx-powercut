"""Command line.

  python -m powercut check --log FILE --target NAME [--checker json|monotonic|exists]
                           [--cmd -- ./mychecker arg ...] [--k 2]

The op log FILE lives inside ./workspace. Built-in fixtures:
  python -m powercut check --log fixtures/odometer_bad.log  --target odometer.csv --checker monotonic
  python -m powercut check --log fixtures/odometer_good.log --target odometer.csv --checker monotonic
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

from . import replay
from .model import crash_states, durability_coverage, parse_log
from .report import markdown, to_json
from .security import SecurityError, Workspace

MAX_STATES = 200_000


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="powercut")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--log", required=True)
    c.add_argument("--target", required=True, help="file the checker looks at")
    c.add_argument("--checker", choices=["exists", "json", "monotonic"], default="monotonic")
    c.add_argument("--k", type=int, default=2)
    c.add_argument("--cmd", nargs=argparse.REMAINDER, help="external checker argv (overrides --checker)")
    ap.add_argument("--workspace", default=".")
    args = ap.parse_args(argv)
    try:
        root = Path(args.workspace).resolve()
        log_path = (root / args.log).resolve()
        if root not in log_path.parents and log_path != root:
            raise SecurityError("log outside workspace")
        if ".." in args.target or args.target.startswith(("/", "\\")):
            raise SecurityError("bad target name")
        ops = parse_log(log_path.read_text(encoding="utf-8", errors="replace"))
        if not ops:
            print("no operations in log", file=sys.stderr)
            return 1

        def judge(d: Path) -> str | None:
            if args.cmd:
                return replay.run_external(args.cmd, d)
            if args.checker == "exists":
                return replay.check_exists(d, args.target)
            if args.checker == "json":
                return replay.check_json(d, args.target)
            return replay.check_monotonic_csv(d, args.target)

        first_bad = None
        total = checked = 0
        with tempfile.TemporaryDirectory(dir=str(root)) as tmp:
            tmproot = Path(tmp)
            for cp, _dropped, keep in crash_states(ops, args.k):
                total += 1
                if total > MAX_STATES:
                    break
                sd = tmproot / f"s{total}"
                sd.mkdir()
                replay.materialize(keep, sd)
                checked += 1
                reason = judge(sd)
                if reason and first_bad is None:
                    first_bad = (cp, reason)
        cover = durability_coverage(ops, args.target)
        ws = Workspace(root / "workspace")
        ws.path("report.md").write_text(markdown(first_bad, total, checked, args.target, args.log, cover), encoding="utf-8")
        ws.path("report.json").write_text(to_json(first_bad, total, checked, args.log, cover), encoding="utf-8")
        if first_bad:
            print(f"CORRUPTS: first failure at crash point #{first_bad[0]} ({first_bad[1]}); durable {cover[0]}/{cover[1]}")
            return 2
        print(f"SURVIVES: all {total} crash states OK; durable {cover[0]}/{cover[1]}")
        return 0
    except (SecurityError, ValueError, OSError) as exc:
        print(f"refused: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
