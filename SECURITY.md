# Security model — qnx-powercut

## What this tool is for
A reliability test for your **own** QNX application: it shows whether your app's data
survives a power cut, and which write is the weak point. It never attacks anything.

## Boundaries enforced in code
- **No network, no shell.** Host side: Python standard library; the only subprocess path is
  an optional user-supplied checker, run with an argv list (never a shell string), a minimal
  environment, a timeout, inside the crash-state directory.
- **Sandbox.** The op log must be inside the workspace; the target name cannot contain `..`
  or be absolute; crash states are built in a temp dir created inside the workspace and
  removed after. The recorder logs paths **relative** to the data root, so no absolute path
  from the target machine ends up in a log.
- **Untrusted input.** The op log is parsed tolerantly, size-capped (200k ops, 1 MB payload),
  never executed. The crash-state space is bounded (K and a hard cap on states).
- **Redaction.** Emails, home paths, env usernames/hostnames and non-VM IPs are masked in
  reports, and `scripts/check_before_publish.py` scans every file before publishing.
- **Target C code** uses only libc file calls; no network headers, no threads.

## Threats considered
| Threat | Mitigation |
|---|---|
| Malicious op log escaping the sandbox via a crafted path | relative-only paths; `..`/absolute rejected; temp dir inside workspace |
| User checker running arbitrary shell | argv list only, `shell=False`, timeout, minimal env |
| Personal path/host leaking into a shared log or report | recorder logs relative paths; redaction + pre-publish scan |
| Resource exhaustion from a huge log | op/payload/state caps |
