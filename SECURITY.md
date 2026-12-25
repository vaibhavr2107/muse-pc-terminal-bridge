# Security Policy

Muse PC Terminal Bridge runs commands on the owner's PC only inside a
time-boxed window the owner authorized (PIN in the app, or an explicit
chat instruction the agent clicks through). It contains no network code.

## Threat model, plainly
- Anyone with local access to your unlocked PC and the queue folder can
  drop a command file; it runs only while you have authorized a window,
  under the mode/allowlist you chose. Pause revokes immediately.
- Allowlist `"*"` is effectively terminal-level. Treat a long authorized
  window like leaving a terminal open.
- Commands are visible in the window, `logs/audit.log`, and queue/result
  files. Never put real secrets in commands.
- The PIN is stored only as a salted PBKDF2 hash in `data/config.json`.
  Never share the PIN or config file.

## Reporting
Open a GitHub issue for non-sensitive problems. For anything that could
let commands run without owner authorization, use GitHub's private
vulnerability reporting on this repository instead of a public issue.
