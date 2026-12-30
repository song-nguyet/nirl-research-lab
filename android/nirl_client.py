#!/usr/bin/env python3
"""NIRL Termux/PC CLI client (stdlib only): status + report download.

Usage:
  NIRL_API_TOKEN=... python nirl_client.py --url https://lab.example.org summary
  python nirl_client.py --url http://127.0.0.1:8765 repos|claims|findings|evidence|reports
  python nirl_client.py --url https://... download NIRL-OVERALL.md
Token comes from NIRL_API_TOKEN env or --token-file (chmod 600); never argv
(argv is visible in `ps`). HTTPS required except loopback.
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ENDPOINTS = {"summary": "/api/summary", "repos": "/api/repositories",
             "claims": "/api/claims", "findings": "/api/findings",
             "evidence": "/api/experiments", "reports": "/api/reports",
             "security": "/api/security"}


def validate(url: str) -> str:
    p = urlparse(url)
    if p.scheme == "https":
        return url.rstrip("/")
    if p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost", "::1"):
        return url.rstrip("/")
    raise SystemExit("Refusing non-HTTPS URL (http allowed only for loopback). "
                     "Use a TLS reverse proxy for LAN access.")


def fetch(base: str, path: str, token: str) -> bytes:
    req = urllib.request.Request(base + path, headers={"Accept": "application/json"})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=20) as resp:  # nosec B310
        return resp.read()


def main() -> int:
    ap = argparse.ArgumentParser(prog="nirl-client")
    ap.add_argument("--url", default=os.environ.get("NIRL_URL", "http://127.0.0.1:8765"))
    ap.add_argument("--token-file", default=os.environ.get("NIRL_TOKEN_FILE", ""))
    ap.add_argument("command", choices=[*ENDPOINTS, "download"])
    ap.add_argument("arg", nargs="?", default="")
    args = ap.parse_args()
    token = os.environ.get("NIRL_API_TOKEN", "")
    if args.token_file:
        token = Path(args.token_file).read_text().strip()
    base = validate(args.url)
    if args.command == "download":
        name = Path(args.arg).name
        if not name.endswith(".md"):
            raise SystemExit("download needs a report filename, e.g. NIRL-OVERALL.md")
        data = fetch(base, "/reports/" + name, token)
        Path(name).write_bytes(data)
        print(f"saved {name} ({len(data)} bytes)")
        return 0
    body = fetch(base, ENDPOINTS[args.command], token)
    print(json.dumps(json.loads(body), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
