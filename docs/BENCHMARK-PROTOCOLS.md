# Benchmark protocols

## Evidence levels
E0 source/CI inspection · E1 unit/synthetic · E2 real models/data ·
E3 held-out + baselines + multi-seed + statistics · E4 independent
third-party reproduction ([REPRODUCTION.md](REPRODUCTION.md)).
Statuses: PASS / FAIL / INCONCLUSIVE / NOT_RUN. Never PASS without running;
failed results are never deleted; author-run ≠ independent reproduction.

## Protocol rules (all suites)
1. Pin audited commit SHA + source-manifest SHA-256 before running
   (`evidence/manifests/scan.json`); audited repos are read-only.
2. Fixed, recorded random seeds; ≥3 seeds for any statistical claim (E3),
   report mean + 95% CI, not a single run.
3. Baselines: every claim names at least one baseline (trivial/naive and,
   where feasible, the strongest published alternative). No baseline, no PASS
   above E1.
4. Held-out data for E3: tuning data ≠ evaluation data; record dataset hash.
5. Record environment (OS/Python/package versions, CPU/RAM/GPU), exact
   command, raw result, limitations — into the signed evidence ledger.
6. Negative controls: include an attack/ablation that should fail
   (e.g. MITM without PSK, Gram dictionary attack) so PASS means something.
7. Resource budget declared up front (time/RAM); timeouts are INCONCLUSIVE,
   not PASS.
8. Synthetic reimplementations (E1) must state they are not the audited repo's
   own code path, and which parts were not reimplemented.

## Suites
| Suite | Claim area | Level today | Entry point |
|---|---|---|---|
| HoloNeuralese HRR capacity/redaction/stego | HOLO-* | E1 synthetic | `nirl.py bench-phase1` |
| SDK crypto RFC vectors + MITM/nonce probes | SDK-* | E1 | `nirl.py bench-phase1` |
| UCB Gram/noise/Procrustes attacks | UCB-* | E1 | `nirl.py bench-phase1` |
| JEPA / JKO / stego-SSPJ reimplementations | JEPA-*, JKO-*, STEGO-* | E1 | `nirl.py bench-phase2` |

Per-suite detail lives in `benchmarks/*/README.md` (owned by the benchmark
team); dashboard Benchmark Center surfaces the numeric metrics from ledger
raw results. Upgrading any suite to E2/E3 requires real models/data,
held-out splits and multi-seed stats per rules 2–4.
