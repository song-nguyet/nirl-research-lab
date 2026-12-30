# Security policy (NIRL v3.1)

1. **Untrusted target code runs only in the sandbox** (fail-closed): no
   Docker/isolation available ⇒ `NOT_RUN`, never a bare host run.
2. Sandbox default: no network, read-only target tree, write scope limited
   to a scratch/results directory, CPU/memory/time limits recorded in the
   experiment record.
3. **Secrets never enter the repo or the evidence ledger**: no tokens,
   private keys, signing seeds or `.env` values in commits, records or
   reports. Signing keys live outside git; a leaked key is rotated and the
   rotation is recorded.
4. An **unauthenticated-by-default** configuration in a target (handshake,
   API, bus) is a finding even if an opt-in secure mode exists.
5. Privacy/obfuscation claims are tested with attacker models (dictionary,
   Gram, adaptive alignment), not by inspecting the transform's intent.
6. Vulnerability details follow the target owner's disclosure channel;
   NIRL reports state impact and reproduction scope without publishing
   weaponised payloads beyond what verification requires.
7. Registry/provenance data (URLs, owners, licenses) is copied from source
   evidence, never guessed; unverifiable fields stay `null`.
