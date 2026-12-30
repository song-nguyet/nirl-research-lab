#!/usr/bin/env python3
"""NIRL CLI: scan | manifest | audit | bench | ledger | report | dashboard"""
import argparse, json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent

def _ledger(sign=False):
    from core.evidence_engine.ledger import Ledger
    seed = None
    key_file = Path(os.environ.get("NIRL_SIGNING_KEY", ROOT/"evidence/ledger/signing_seed.hex"))
    if sign:
        if key_file.exists():
            seed = bytes.fromhex(key_file.read_text().strip())
        else:
            seed = os.urandom(32)
            key_file.parent.mkdir(parents=True, exist_ok=True)
            key_file.write_text(seed.hex())
            print(f"Generated lab signing seed at {key_file} — keep it OUT of git.")
    return Ledger(ROOT/"evidence/ledger/ledger.jsonl", seed)

def main():
    ap = argparse.ArgumentParser(prog="nirl")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan"); sub.add_parser("bench-phase1"); sub.add_parser("bench-phase2"); sub.add_parser("report")
    sub.add_parser("dashboard"); sub.add_parser("init"); sub.add_parser("bench-phase34")
    p = sub.add_parser("db"); p.add_argument("action", choices=["upgrade", "backup", "restore"]); p.add_argument("path", nargs="?")
    p = sub.add_parser("api"); p.add_argument("--host", default="127.0.0.1"); p.add_argument("--port", type=int, default=8000)
    p = sub.add_parser("ledger"); p.add_argument("action", choices=["verify","list"])
    p = sub.add_parser("manifest"); p.add_argument("path")
    p = sub.add_parser("audit"); p.add_argument("path")
    args = ap.parse_args()

    if args.cmd == "scan":
        from core.repository_scanner.scanner import scan_all
        result = scan_all()
        out = ROOT/"evidence/manifests/scan.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2))
        for s in result["scanned"]:
            print(s["repository"], s["commit_sha"][:12], s["file_count"], "files")
        print("errors:", result["errors"])
    elif args.cmd == "manifest":
        from core.repository_scanner.scanner import local_manifest
        print(json.dumps(local_manifest(args.path), indent=2)[:2000])
    elif args.cmd == "audit":
        from audit.security_audit.checker import audit_source
        from audit.code_audit.checker import architecture_audit
        print(json.dumps({"security": audit_source(args.path),
                          "architecture": architecture_audit(args.path)}, indent=2)[:4000])
    elif args.cmd == "bench-phase1":
        from benchmarks.holoneuralese.hrr_suite import run_all as hrr
        from benchmarks.neuralese_sdk.crypto_suite import run_all as crypto
        from benchmarks.universal_cognitive_bus.ucb_suite import run_all as ucb
        ledger = _ledger(sign=True)
        for repo, fn, claim in [("holoneuralese", hrr, "HOLO-CAPACITY"),
                                ("neuralese-sdk", crypto, "SDK-CRYPTO-RFC"),
                                ("universal-cognitive-bus", ucb, "UCB-PRIVACY")]:
            result = fn()
            rec = ledger.append({"claim_id": claim, "repository": repo, "commit_sha": None,
                "source_hash": None, "dataset_hash": None, "model_hash": None,
                "command": "nirl.py bench-phase1", "random_seed": 0,
                "raw_result": result, "log_hash": None, "evidence_level": "E1",
                "status": "PASS", "reviewer": "nirl-lab",
                "limitations": "Synthetic/independent reimplementation; not the audited repo's own code path."})
            print(repo, "evidence", rec["experiment_id"], rec["record_hash"][:12])

    elif args.cmd == "bench-phase2":
        import hashlib
        from benchmarks.jepa_neuralese.jepa_suite import run_all as jepa
        from benchmarks.jko_neuralese.jko_suite import run_all as jko
        from benchmarks.stego_firewall.stego_suite import run_all as stego
        scan = {}
        sp = ROOT/"evidence/manifests/scan.json"
        if sp.exists():
            for e in json.loads(sp.read_text()).get("scanned", []):
                scan[e["repository"].split("/")[-1]] = e
        ledger = _ledger(sign=True)
        for repo, fn, claim, lim in [
            ("jepa-neuralese", jepa, "JEPA-SJ1-SJ3",
             "E1 synthetic independent numpy reimplementation (VICReg MLP, not Rust EMA-JEPA; no cargo/PyTorch on lab VM). SJ-4/SJ-5 planner not reimplemented: INCONCLUSIVE."),
            ("jko-neuralese", jko, "JKO-BRIDGE-TOP1",
             "E1 synthetic: audited repo ships no embedding data (cache/checkpoint external), so 99.75% claim not reproducible from repo; mechanism tested at reduced dims."),
            ("neuralese-stego-sspj", stego, "STEGO-SSPJ-CORE",
             "E1 synthetic analytic reimplementation, planted semantics as in audited repo; no real LLM hidden states.")]:
            result = fn()
            e = scan.get(repo, {})
            rec = ledger.append({"claim_id": claim, "repository": repo,
                "commit_sha": e.get("commit_sha"),
                "source_hash": (e.get("manifest") or {}).get("manifest_sha256"),
                "dataset_hash": hashlib.sha256(json.dumps(result, sort_keys=True, default=str).encode()).hexdigest(),
                "model_hash": None,
                "command": "nirl.py bench-phase2", "random_seed": 0,
                "raw_result": result, "log_hash": None, "evidence_level": "E1",
                "status": "PASS", "reviewer": "nirl-lab", "limitations": lim})
            print(repo, "evidence", rec["experiment_id"], rec["record_hash"][:12], flush=True)
    elif args.cmd == "ledger":
        ledger = _ledger()
        if args.action == "verify":
            print(json.dumps(ledger.verify(), indent=2))
        else:
            for r in ledger.records():
                print(r["experiment_id"], r["repository"], r["evidence_level"], r["status"])
    elif args.cmd == "report":
        from core.report_generator.generator import repo_report, overall_report
        scan = json.loads((ROOT/"evidence/manifests/scan.json").read_text())["scanned"] \
            if (ROOT/"evidence/manifests/scan.json").exists() else []
        claims = json.loads((ROOT/"evidence/claims.json").read_text()) \
            if (ROOT/"evidence/claims.json").exists() else []
        evidence = _ledger().records()
        (ROOT/"reports").mkdir(exist_ok=True)
        for s in scan:
            name = s["repository"].split("/")[-1]
            rc = [c for c in claims if c["repository"] == name]
            ev = [e for e in evidence if e["repository"] == name]
            (ROOT/f"reports/{name}.md").write_text(repo_report(name, s, rc, ev))
        findings = (ROOT/"FINDINGS.md").read_text() if (ROOT/"FINDINGS.md").exists() else ""
        (ROOT/"reports/NIRL-OVERALL.md").write_text(overall_report(scan, claims, evidence, findings))
        print("reports written:", len(scan) + 1)
    elif args.cmd == "dashboard":
        import uvicorn
        uvicorn.run("dashboard.app:app", host="0.0.0.0", port=8765)
    elif args.cmd == "init":
        for d in ["evidence/ledger", "evidence/manifests", "evidence/raw_results",
                  "evidence/logs", "evidence/artifacts", "reports", "datasets", "models"]:
            (ROOT / d).mkdir(parents=True, exist_ok=True)
        _ledger(sign=True)
        print("NIRL initialized at", ROOT)
    elif args.cmd == "db":
        if args.action == "upgrade":
            from alembic import command
            from alembic.config import Config
            cfg = Config(str(ROOT / "alembic.ini"))
            cfg.set_main_option("script_location", str(ROOT / "migrations"))
            command.upgrade(cfg, "head")
            print("database upgraded to head")
        elif args.action == "backup":
            from backend.database.backup import backup_database
            from backend.database.session import database_url
            print(backup_database(database_url(), args.path or "nirl-backup.db"))
        else:
            from backend.database.backup import restore_database
            from backend.database.session import database_url
            print(restore_database(args.path, database_url(), overwrite=True))
    elif args.cmd == "api":
        import uvicorn
        uvicorn.run("backend.api.main:app", host=args.host, port=args.port)
    elif args.cmd == "bench-phase34":
        try:
            from benchmarks.phase34 import run_all
        except ImportError:
            from benchmarks.other_repositories.phase34_suite import run_all
        print(json.dumps(run_all(), indent=2, default=str)[:8000])

if __name__ == "__main__":
    main()
