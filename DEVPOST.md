# qnx_powercut

Author: Stealth0x

## Inspiration

Application data can be lost on power failure even on a power-safe filesystem.

## What it does

Logs persistence operations and checks modeled crash states and durability coverage.

## How we built it

C wrappers log operations; a Python standard-library analyzer reconstructs and checks crash states.

## Challenges

The model operates at operation granularity and cannot model every flash reordering.

## Accomplishments

On QNX 8.0 QEMU, the bad odometer corrupted at crash point #1 with 0 of 3 values durable; the good one survived all 25 crash states with 3 of 3 durable.

## What we learned

Results depend on instrumenting every persistence path.

## What's next

Widen the search by raising the bound on unflushed writes.

## Built with

QNX SDP 8.0, QEMU x86_64, C, Python standard library, qcc.
