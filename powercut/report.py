from __future__ import annotations

import json

from .security import redact


def plain_words(first_bad, total_states, data_name) -> str:
    if first_bad is None:
        return (f"Every one of the {total_states} crash points left the data usable. "
                "This app survives a sudden power cut.")
    cp, reason = first_bad
    return (f"If power is cut right after operation #{cp}, the data is corrupt: {reason}. "
            f"The app does not write {data_name} in a power-safe way.")


def markdown(first_bad, total_states, checked_states, data_name, app, durable=None) -> str:
    verdict = "SURVIVES" if first_bad is None else "CORRUPTS DATA"
    lines = [f"# Power-cut report: {app}", "",
             f"**Verdict: {verdict}**", "",
             plain_words(first_bad, total_states, data_name), "",
             f"- crash states checked: {checked_states}",
             f"- first failing crash point: {first_bad[0] if first_bad else '-'}"]
    if durable is not None:
        d, w = durable
        lines += [f"- values written to {data_name}: {w}; made power-safe (fsync): {d}"]
        if w and d < w:
            lines += ["", f"**{w - d} of {w} saved values can vanish on a power cut** "
                      "because they were never flushed to storage."]
    if first_bad:
        lines += ["", "## Fix", "Write a temp file, `fsync` it, `rename` it over the target, then "
                  "`fsync` the directory. Never rewrite the live file in place without `fsync`."]
    return redact("\n".join(lines)) + "\n"


def to_json(first_bad, total_states, checked_states, app, durable=None) -> str:
    return json.dumps({
        "app": app,
        "verdict": "survives" if first_bad is None else "corrupts",
        "first_fail_crash_point": first_bad[0] if first_bad else None,
        "first_fail_reason": first_bad[1] if first_bad else None,
        "total_crash_states": total_states,
        "checked_crash_states": checked_states,
        "values_written": None if durable is None else durable[1],
        "values_durable": None if durable is None else durable[0],
    }, indent=2)
