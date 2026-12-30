"""NIRL dashboard (FastAPI + server-rendered HTML; light enough for the VM/phone browser).
Shows spec-11 items from evidence ledger, claim registry and scan manifests."""
import json
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse

ROOT = Path(__file__).resolve().parent.parent
app = FastAPI(title="NIRL Dashboard")

def _ledger():
    p = ROOT/"evidence/ledger/ledger.jsonl"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
def _claims():
    p = ROOT/"evidence/claims.json"
    return json.loads(p.read_text()) if p.exists() else []
def _scans():
    p = ROOT/"evidence/manifests/scan.json"
    return json.loads(p.read_text()).get("scanned", []) if p.exists() else []

@app.get("/api/summary")
def summary():
    ev, cl, sc = _ledger(), _claims(), _scans()
    by_status, by_level = {}, {}
    for e in ev:
        by_status[e["status"]] = by_status.get(e["status"],0)+1
        by_level[e["evidence_level"]] = by_level.get(e["evidence_level"],0)+1
    return {"repositories": len(sc), "claims": len(cl), "experiments": len(ev),
            "status": by_status, "evidence_levels": by_level,
            "repos": [{"repository": s["repository"], "commit": s["commit_sha"][:12],
                       "files": s["file_count"]} for s in sc]}

@app.get("/api/evidence")
def evidence():
    return JSONResponse(_ledger())

@app.get("/", response_class=HTMLResponse)
def index():
    s = summary()
    rows = "".join(f"<tr><td>{r['repository']}</td><td><code>{r['commit']}</code></td>"
                   f"<td>{r['files']}</td></tr>" for r in s["repos"])
    return f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<title>NIRL Dashboard</title><style>body{{font-family:system-ui;margin:2rem;background:#0b0f14;color:#e6edf3}}
table{{border-collapse:collapse}}td,th{{border:1px solid #30363d;padding:.4rem .8rem}}
.card{{display:inline-block;border:1px solid #30363d;border-radius:8px;padding:1rem;margin:.3rem}}</style></head>
<body><h1>NIRL — Neuralese Independent Research Lab</h1>
<div class="card">Repositories<br><b>{s['repositories']}</b></div>
<div class="card">Claims<br><b>{s['claims']}</b></div>
<div class="card">Experiments<br><b>{s['experiments']}</b></div>
<div class="card">PASS/FAIL/INCONCLUSIVE/NOT_RUN<br><b>{s['status']}</b></div>
<div class="card">E0–E4<br><b>{s['evidence_levels']}</b></div>
<h2>Repository audit progress</h2><table><tr><th>Repo</th><th>Commit</th><th>Files</th></tr>{rows}</table>
<p>Evidence ledger: <a href="/api/evidence">/api/evidence</a> · Reports in <code>reports/</code></p>
</body></html>"""
