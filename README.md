# NIRL Research Lab — Kiểm toán độc lập hệ Neuralese
## V4.0.0-omega (2026-12-30) — Cosmic-Scale Universal Research Infrastructure
See docs/OMEGA-IMPLEMENTATION.md. Federation + simulation labs: `python3 -m nirl.omega.run_omega`.

## V3.1.0 (2026-12-30) — Universal Research Expansion

NIRL expanded from a Neuralese-focused lab to universal multi-domain research
infrastructure: 16 research domains (`nirl/domains/`), universal target
registry (22 targets), claim intelligence with enforced PASS gate, universal
experiment engine, 6-suite benchmark matrix executed and recorded in the signed
evidence ledger (30 records, verify valid), model adapter hub (12 providers),
dataset provenance, hardware profiler, security lab, cross-lab review with
conflict registry, reproduction manager, evidence portal with RBAC, and
`/api/v1/*` universal API groups. See `docs/V31-ARCHITECTURE.md`,
`docs/V31-MIGRATION.md`, `docs/V31-ACCEPTANCE.md`,
`docs/V31-IMPLEMENTATION-REPORT.md`. Negative/NOT_RUN results preserved:
cloud adapters, OLMoE, Android physical device, Docker execution and E4
independent reproduction remain NOT_RUN on this VM.


## V3.0.0 (2026-12-30) — Deep Independent Research Lab
Fail-closed sandbox + hardened runner, original-code adapters (NTP/UCB),
claim intelligence (preregistration, claim-to-code graph), mathematical
verification (SymPy/mpmath; Lean NOT_RUN), dashboard 17 views, evidence
anchoring + key registry. Real-data E2 experiments in the signed ledger
(24 records): Holo anchor PASS, HRR capacity on real vectors FAIL,
JKO bridge below claim threshold, UCB privacy FAIL, NTP original-path
NOT_RUN (no Docker on lab VM). Acceptance: `docs/ACCEPTANCE-V3.md`.
Tests: 106 passed, 1 skipped.

## V2.0.0 (2026-12-30)
Nền tảng lab đầy đủ theo Master Build Specification V2: backend FastAPI + SQLAlchemy/Alembic
(20 bảng, auth token + rate limit + audit log, 20 endpoint `/api/v1/*`, OpenAPI), dashboard
10 view (Plotly, search/filter/export), Android client APK native + Termux client, evidence
ledger JSON Schema + hash chain + Ed25519 + signed checkpoint, claim registry 22 claim
(10 CONFIRMED / 8 REJECTED / 3 INCONCLUSIVE / 1 NOT_RUN), ledger 16 record verify valid.
Phase 3-4 benchmark độc lập đã chạy: sheaf, category-topos, koopman, quantum-fisher,
axiom-latentshark, yang-mills-rg, ads-cft, pocket-lab (E1 synthetic reimplementation,
không chạy mã gốc ngoài sandbox). CI 9 workflow + umbrella, Docker Compose, Makefile.

Cài đặt: `python -m venv .venv && .venv/bin/pip install -e ".[dev]"` rồi
`python nirl.py init && python nirl.py db upgrade && python nirl.py api` (API :8000),
`python nirl.py dashboard` (:8765), `pytest -q`. Chi tiết: docs/INSTALL-PC.md,
docs/INSTALL-ANDROID.md, docs/ACCEPTANCE-V2.md, docs/REPRODUCTION.md.
Giới hạn thật: VM kiểm toán không có Docker daemon (compose validate bằng parse, build
trong CI), APK debug-signed chưa test máy thật, PostgreSQL chưa test server thật,
bằng chứng E1 chưa E2/E4, Rust/PyO3 chưa triển khai (không cargo trên VM).


Repo này chứa kết quả **kiểm toán bảo mật và tính đúng đắn độc lập** cho toàn bộ hệ GitHub neuralese của [@song-nguyet](https://github.com/song-nguyet). Mọi kết quả nằm ở đây; **các repo gốc không bị sửa** trong quá trình kiểm toán.

## Mục đích
Trả lời, bằng mã nguồn và bằng chứng chạy thật, câu hỏi: phần nào của hệ neuralese đủ tin để truyền trạng thái AI hoặc xử lý dữ liệu riêng tư, phần nào chỉ là nghiên cứu, và claim nào rộng hơn điều kiện đã đo.

## Phạm vi
23 repo riêng của song-nguyet tại 2026-12-30. Trong phạm vi: 14 repo neuralese cốt lõi + 6 repo liên quan. Ngoài phạm vi: `voynich-lab` (không thuộc hệ), chính repo này, và 43 fork của người khác.

### Cốt lõi (14)
| Repo | Ngôn ngữ | Vai trò | Trạng thái kiểm toán |
|---|---|---|---|
| [neuralese-sdk](audits/neuralese-sdk.md) | Rust + Python | Giao thức dây NTP v0.2–v0.5, X25519, AEAD | SÂU (NTP v0.4) |
| [universal-cognitive-bus](audits/universal-cognitive-bus.md) | Rust + Python | Bus vector chung, split-inference privacy | SÂU (bảo vệ dữ liệu) |
| [holoneuralese](audits/holoneuralese.md) | Python + Rust | Capsule holographic, stego firewall | Khung + ban đầu |
| [neuralese-pocket-lab](audits/neuralese-pocket-lab.md) | JavaScript/Android | Inspector crypto trên điện thoại | Khung + ban đầu |
| [jepa-neuralese](audits/jepa-neuralese.md) | Rust | JEPA pocket lab, planning | SÂU Phase 2 |
| [neuralese-stego-sspj](audits/neuralese-stego-sspj.md) | Python | Giấu tin trong latent, SSPJ | SÂU Phase 2 |
| [axiom-latentshark](audits/axiom-latentshark.md) | Rust | Radar RMT phát hiện wiretap | Khung + ban đầu |
| [ads-cft-neuralese](audits/ads-cft-neuralese.md) | Rust | Nén holographic MERA | Khung + ban đầu |
| [category-topos-neuralese](audits/category-topos-neuralese.md) | Rust | Heyting/topos logic layer | Khung + ban đầu |
| [jko-neuralese](audits/jko-neuralese.md) | Python | Cầu embedding liên họ model | SÂU Phase 2 |
| [koopman-neuralese](audits/koopman-neuralese.md) | Rust | EDMD + mean-field game | Khung + ban đầu |
| [quantum-fisher-neuralese](audits/quantum-fisher-neuralese.md) | Rust | Lindblad/Fisher channel | Khung + ban đầu |
| [sheaf-neuralese](audits/sheaf-neuralese.md) | Rust | Sheaf cohomology consistency | Khung + ban đầu |
| [yang-mills-rg-neuralese](audits/yang-mills-rg-neuralese.md) | Rust | Gauge/RG consistency | Khung + ban đầu |

### Liên quan (6)
| Repo | Ngôn ngữ | Vai trò | Trạng thái |
|---|---|---|---|
| [holoneuralese-science](audits/holoneuralese-science.md) | Python | Thí nghiệm capacity/falsification HoloNeuralese | Khung |
| [song-nguyet.github.io](audits/song-nguyet.github.io.md) | Python/HTML | Hub: claims ledger, trang giải thích, bằng chứng | Khung |
| [nemro](audits/nemro.md) | Dart/Flutter | App khám phá vòng AI–não, không EEG | Khung |
| [open-agi-coding-agent](audits/open-agi-coding-agent.md) | Python | Coding agent runtime safety-first | Khung |
| [ai-lab-cockpit](audits/ai-lab-cockpit.md) | Python/Android | Cockpit điều khiển Hermes/AI-Scientist/Evolver | Khung |
| [relay-atlas-observatory](audits/relay-atlas-observatory.md) | JavaScript | Observatory báo cáo relay-atlas | Khung |

## Phương pháp
Xem [methodology/audit-criteria.md](methodology/audit-criteria.md). Nguyên tắc: đọc mã thật, chạy kiểm chứng khi khả thi, ghi finding kèm `file:dòng`, phân biệt **đã kiểm chứng** / **suy luận**, không bịa kết quả chưa kiểm, mức độ nghiêm trọng theo [bảng tổng hợp](FINDINGS.md).

## Trạng thái Phase 2 (2026-12-30)
- **Sâu Phase 2:** jepa-neuralese, jko-neuralese, neuralese-stego-sspj — benchmark độc lập E1 chạy thật, ghi evidence ledger ký Ed25519; xem `benchmarks/*/README.md` và claim registry (12 claim).

## Trạng thái vòng 1 (2026-12-30)
- **Sâu:** NTP v0.4 trong neuralese-sdk và bảo vệ dữ liệu Universal Cognitive Bus — hai ưu tiên của chủ hệ.
- **Khung + ban đầu:** 12 repo cốt lõi còn lại và 6 repo liên quan — claim chính, bề mặt bảo mật, trạng thái test đã biết, câu hỏi cho vòng sau.
- Kết luận vòng 1: xem [FINDINGS.md](FINDINGS.md). Chưa phần nào được khuyến nghị cho dữ liệu riêng tư production; bản Rust NTP v0.4 gần nhất nhưng cần PSK bắt buộc + rà soát độc lập thêm.

---

## NIRL software (Master Build Specification v1.0)

Installable, executable audit lab — not just reports. Architecture per spec §3:
`core/` (repository scanner, source analyzer, experiment runner, benchmark engine,
evidence engine, report generator), `audit/` (mathematical/code/security/scientific/
architecture), `benchmarks/` (independent suites), `evidence/` (signed ledger,
manifests), `dashboard/` (FastAPI), `sandbox/` (Docker isolation), `docs/`, `tests/`.

### Install & run
```sh
python3 -m venv venv && ./venv/bin/pip install numpy scipy fastapi "pydantic>=2" uvicorn pytest hypothesis httpx
./venv/bin/python -m pytest -q          # 15 tests
./venv/bin/python nirl.py scan          # 16 repos: commit SHA + SHA-256 manifests
./venv/bin/python nirl.py bench-phase1  # HoloNeuralese + SDK crypto + UCB attacks -> signed ledger
./venv/bin/python nirl.py ledger verify # hash chain + Ed25519 signatures
./venv/bin/python nirl.py report        # 12-section reports + overall
./venv/bin/python nirl.py dashboard     # http://localhost:8765
```
PC: [docs/INSTALL-PC.md](docs/INSTALL-PC.md) · Android/Termux: [docs/INSTALL-ANDROID.md](docs/INSTALL-ANDROID.md) ·
External reproduction (E4): [docs/REPRODUCTION.md](docs/REPRODUCTION.md) ·
Threat model: [security/THREAT-MODEL.md](security/THREAT-MODEL.md)

### Evidence rules
E0 source/CI · E1 unit/synthetic · E2 real models/data · E3 held-out+baselines+multi-seed+stats ·
E4 independent third-party reproduction. Statuses PASS/FAIL/INCONCLUSIVE/NOT_RUN.
Never PASS without running; failed results are never deleted; author-run experiments are
never called independent reproduction. SHA-256 chaining alone does not stop a full-ledger
rewrite — records are Ed25519-signed and the head hash must be anchored independently.

### v1.0 measured results (E1, synthetic/independent reimplementations)
- HRR capacity d=1024: Top-1 K=32 99.4%, K=48 94.9%, K=96 64.5%; surgical redaction kept
  branch cosine 0.38 vs removed 0.08; spread-spectrum bit recovery 100% (firewall probe).
- Crypto: RFC 7748/8439/5869 vectors pass; MITM succeeds without PSK auth, blocked by
  PSK transcript MAC; nonce reuse leaks plaintext XOR.
- UCB: Gram dictionary attack, sigma=0.01 noise probe and Procrustes adaptive attacker
  each identify 100% of tokens (3 seeds) — rotation+noise is not privacy (F-08/F-09).

> **NIRL Omega core** (universal registry, data federation, institutes, cosmic knowledge graph, simulation labs, governance, evidence) now also lives as a standalone package: [song-nguyet/nirl-omega-core](https://github.com/song-nguyet/nirl-omega-core) v1.0.0, extracted from v4.0.0-omega. Code and evidence here remain unchanged.
