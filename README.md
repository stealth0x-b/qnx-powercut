# qnx-powercut

**Does your QNX app lose data when the car is switched off?**

An ECU loses power abruptly every single time the key turns off. QNX 8.0's own
filesystem is power-safe, but your *application* data — the odometer, event logs,
calibration, settings — is only as safe as the way the app writes it. An app that
rewrites a file in place, or skips `fsync`, or renames without flushing the directory,
can lose or corrupt the last readings on a power cut even though it "returned success".
There are research tools for this on Linux (CrashMonkey, Mohan et al., OSDI 2018) but
nothing that tests *application-level* crash consistency on QNX. This does.

## What it does
1. `target/pc_io.h` — a tiny header. Replace `open/write/fsync/rename/...` with `pc_*`
   and every durability-relevant operation is logged as JSON lines. No threads, no network;
   it just wraps libc. Two demo apps show the wrong and right way:
   `odometer_bad.c` (in-place rewrite, no fsync) and `odometer_good.c`
   (temp file + fsync + atomic rename + directory fsync).
2. `powercut/` — the host analyzer. It reads the op log and enumerates every **crash state**:
   each prefix of the operations, minus up to K writes the write-back cache may not have
   flushed (bounded black-box crash testing). It rebuilds each state in a temp dir and
   checks it (built-in: file exists / parses as JSON / numbers never go backwards; or your
   own checker as an argv list). It reports the **first** operation whose interruption
   corrupts the data, and how many saved values were ever made power-safe.

## Try it without hardware
Logs recorded from the two demo apps ship in `fixtures/`:
```
python -m powercut check --log fixtures/odometer_bad.log  --target odometer.csv --checker monotonic
python -m powercut check --log fixtures/odometer_good.log --target odometer.csv --checker monotonic
```
Expected: the bad app corrupts (and 0 of 3 values were power-safe); the good app survives
every crash state (3 of 3 power-safe). Reports land in `./workspace/`.

## On a real QNX 8.0 target
```
qcc -Vgcc_ntox86_64 -o odometer_good target/odometer_good.c
./odometer_good /var/data /tmp/ops.log      # run your instrumented app
# copy ops.log to the host, into ./ , then:
python -m powercut check --log ops.log --target odometer.csv --cmd -- ./my_checker odometer.csv
```

## Honest limits
- The model drops at most K un-fsync'd writes per crash point and does not model byte-level
  torn writes inside one `write()`; it works at operation granularity. Raising K widens the
  search. This finds the common application bugs (missing fsync, in-place rewrite, rename
  without dir fsync), not every exotic reordering a specific flash FTL could produce.
- Results are only as good as the op log: instrument every path the app persists.

## Safety
No network, no listening ports, no shell. Host side is Python standard library only. All
file I/O, including the temp crash-state dirs, stays inside the workspace. Reports redact
emails, home paths, usernames and non-VM IPs. See `SECURITY.md`. Run
`python scripts/check_before_publish.py` before sharing.

MIT License. (c) 2026 Stealth0x.

## Verified on real QNX 8.0

QNX SDP 8.0, QEMU x86_64 VM:

- All target C programs compile with `qcc -Vgcc_ntox86_64 -Wall -Wextra` with no warnings.
- `odometer_bad` showed corruption at crash point #1, with 0 of 3 values durable; `odometer_good` survived all 25 crash states, with 3 of 3 values durable.

Measurement note: the QNX 8.0 VM ran in QEMU with CPU emulation (no KVM acceleration), so absolute timings differ from real hardware; verdicts and pass/fail results are what is verified.
