#!/usr/bin/env python3
"""NIRL worker: periodically verifies evidence-ledger integrity (read-only).

--check runs one verification and exits 0/1 (container healthcheck).
Default loop logs one JSON line per cycle; it never signs or writes evidence.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def verify_once() -> dict:
    from core.evidence_engine.ledger import Ledger
    result = Ledger(ROOT / "evidence" / "ledger" / "ledger.jsonl").verify()
    return {"worker": "ledger-verify", **result}


def main() -> int:
    ap = argparse.ArgumentParser(prog="nirl-worker")
    ap.add_argument("--interval", type=int, default=3600)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        result = verify_once()
        print(json.dumps(result))
        return 0 if result.get("valid") else 1
    while True:
        try:
            print(json.dumps(verify_once()), flush=True)
        except Exception as exc:  # keep the worker alive; log, don't crash-loop
            print(json.dumps({"worker": "ledger-verify", "valid": False,
                              "error": str(exc)}), flush=True)
        time.sleep(max(60, args.interval))


if __name__ == "__main__":
    sys.exit(main())
