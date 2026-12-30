# NIRL security threat model
Assets: evidence ledger integrity, lab signing seed, audited-repo integrity (read-only),
reviewer machines. Adversaries: malicious audited code, supply-chain compromise,
ledger tampering, credential theft.
Controls: disposable Docker sandbox (network off, read-only, cap-drop, CPU/RAM/pids limits),
no SSH keys/GitHub tokens inside sandbox, credential env-stripping in the experiment runner,
rlimits + timeouts, pinned dependencies, secret scanning (core/source_analyzer),
Ed25519-signed hash-chained ledger + external head-hash anchoring.
Known limits: SHA-256 chaining alone does not stop a full-ledger rewrite (hence signatures +
independent backups); pure-Python crypto here is correctness-only, not constant-time;
Docker availability depends on the host (see sandbox/README.md).
