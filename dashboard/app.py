"""NIRL V2 dashboard (spec section 12): 10 views, FastAPI + Plotly.

Run:  python -m dashboard            (or: uvicorn dashboard.app:app --port 8765)
      python nirl.py dashboard       (existing CLI entry point, port 8765)
Auth: if NIRL_API_TOKEN is set, /api/* and report downloads require
      `Authorization: Bearer <token>` (Android client sends it). HTML views
      stay readable on localhost; put a reverse proxy with TLS in front
      before exposing beyond the LAN. See docs/API.md.
"""
from __future__ import annotations

import csv
import hmac
import io
import json
import os
from html import escape
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response

from dashboard import data

app = FastAPI(title="NIRL Dashboard V2", version="2.0.0")

# V2's 10 views, unchanged (tests/test_dashboard_v2.py pins this list).
VIEWS = [
    ("/", "Overview"), ("/repositories", "Repository Explorer"),
    ("/claims", "Claim Registry"), ("/findings", "Audit Findings"),
    ("/benchmarks", "Benchmark Center"), ("/experiments", "Experiment Monitor"),
    ("/evidence", "Evidence Ledger"), ("/security", "Security Center"),
    ("/reports", "Reports"), ("/settings", "System Settings"),
]

# V3 additions: 10 + 7 = 17 views. Views without dedicated data yet render
# an explicit NOT_RUN status over the real claims/ledger data.
VIEWS_V3 = [
    ("/claim-graph", "Claim Graph"),
    ("/mathematical", "Mathematical Center"),
    ("/red-team", "Security Red Team"),
    ("/privacy", "Privacy Center"),
    ("/reproduction", "Reproduction Center"),
    ("/reviewers", "Reviewer Portal"),
    ("/preregistration", "Preregistration Center"),
]
ALL_VIEWS = VIEWS + VIEWS_V3


def require_token(authorization: str | None = Header(default=None)) -> None:
    expected = os.environ.get("NIRL_API_TOKEN", "")
    if not expected:
        return
    supplied = ""
    if authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="invalid or missing bearer token")


# ---------------------------------------------------------------- filtering
def _filter(rows: list[dict[str, Any]], q: str = "",
            **exact: str) -> list[dict[str, Any]]:
    out = rows
    for key, val in exact.items():
        if val:
            out = [r for r in out if str(r.get(key, "")).lower() == val.lower()]
    if q:
        needle = q.lower()
        out = [r for r in out
               if needle in json.dumps(r, ensure_ascii=False, default=str).lower()]
    return out


# ------------------------------------------------------------------- charts
def _chart(title: str, labels: list[str], values: list[float],
           kind: str = "bar") -> str:
    """Plotly div (CDN script loaded once in layout); table fallback beside it."""
    try:
        import plotly.graph_objects as go
        fig = go.Figure(
            go.Pie(labels=labels, values=values) if kind == "pie"
            else go.Bar(x=labels, y=values))
        fig.update_layout(title=title, template="plotly_dark", height=340,
                          margin={"l": 40, "r": 20, "t": 50, "b": 60})
        return str(fig.to_html(full_html=False, include_plotlyjs=False))
    except Exception:  # plotly missing/broken: page still works without chart
        return f"<p><em>Chart unavailable: {escape(title)}</em></p>"


def _counts_chart(title: str, counts: dict[str, int], kind: str = "bar") -> str:
    items = sorted(counts.items())
    return _chart(title, [k for k, _ in items], [float(v) for _, v in items], kind)


# --------------------------------------------------------------------- HTML
def _layout(title: str, body: str) -> str:
    nav = " · ".join(f'<a href="{href}">{escape(name)}</a>' for href, name in ALL_VIEWS)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NIRL — {escape(title)}</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>body{{font-family:system-ui,sans-serif;margin:1.2rem;background:#0b0f14;color:#e6edf3}}
a{{color:#58a6ff}} table{{border-collapse:collapse;margin:.6rem 0;display:block;overflow-x:auto}}
td,th{{border:1px solid #30363d;padding:.35rem .6rem;text-align:left;vertical-align:top}}
.card{{display:inline-block;border:1px solid #30363d;border-radius:8px;padding:.8rem 1rem;margin:.25rem}}
input,select,button{{background:#161b22;color:#e6edf3;border:1px solid #30363d;padding:.35rem}}
pre{{white-space:pre-wrap;word-break:break-word}} .muted{{color:#8b949e}}</style></head>
<body><h1>NIRL — Neuralese Independent Research Lab</h1><nav>{nav}</nav>
<h2>{escape(title)}</h2>{body}
<p class="muted">API: <a href="/docs">/docs</a> · <a href="/api/summary">/api/summary</a> ·
Export: /api/export/{{repositories,claims,findings,benchmarks,experiments,evidence,reports}}.json|csv</p>
</body></html>"""


def _table(rows: list[dict[str, Any]], columns: list[str], cap: int = 200) -> str:
    if not rows:
        return "<p><em>No rows match.</em></p>"
    head = "".join(f"<th>{escape(c)}</th>" for c in columns)
    body = ""
    for r in rows[:cap]:
        cells = ""
        for c in columns:
            v = r.get(c, "")
            text = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
            cells += f"<td>{escape(text[:220])}</td>"
        body += f"<tr>{cells}</tr>"
    note = f'<p class="muted">Showing {min(cap, len(rows))} of {len(rows)} rows; use export for all.</p>' \
        if len(rows) > cap else f'<p class="muted">{len(rows)} rows.</p>'
    return f"{note}<table><tr>{head}</tr>{body}</table>"


def _search_form(action: str, q: str, filters: dict[str, list[str]],
                 chosen: dict[str, str]) -> str:
    parts = [f'<form method="get" action="{action}">',
             f'<input name="q" value="{escape(q)}" placeholder="search…">']
    for name, options in filters.items():
        opts = '<option value="">any</option>' + "".join(
            f'<option value="{escape(o)}"{" selected" if chosen.get(name) == o else ""}>'
            f"{escape(o)}</option>" for o in options)
        parts.append(f'<label>{escape(name)} <select name="{escape(name)}">{opts}</select></label>')
    parts.append('<button type="submit">Filter</button></form>')
    return "".join(parts)


def _options(rows: list[dict[str, Any]], key: str) -> list[str]:
    return sorted({str(r.get(key, "")) for r in rows if r.get(key)})


# -------------------------------------------------------------------- views
@app.get("/", response_class=HTMLResponse)
def overview() -> str:
    s = data.summary()
    cards = "".join(
        f'<div class="card">{escape(k)}<br><b>{escape(str(v))}</b></div>'
        for k, v in [("Repositories", s["repositories"]), ("Claims", s["claims"]),
                     ("Experiments", s["experiments"]), ("Findings", s["findings"]),
                     ("Reports", s["reports"]),
                     ("PASS/FAIL/…", s["status"]), ("Evidence E0–E4", s["evidence_levels"])])
    charts = (_counts_chart("Claim verdicts", s["claim_verdicts"], "pie")
              + _counts_chart("Findings by severity", s["findings_by_severity"]))
    rows = _table(data.repositories(),
                  ["repository", "commit_sha", "file_count", "license", "has_tests", "has_ci"])
    return _layout("Overview", cards + charts + "<h3>Repositories</h3>" + rows)


@app.get("/repositories", response_class=HTMLResponse)
def repositories_view(q: str = "", license: str = "") -> str:  # noqa: A002
    rows_all = data.repositories()
    rows = _filter(rows_all, q, license=license)
    form = _search_form("/repositories", q, {"license": _options(rows_all, "license")},
                        {"license": license})
    links = "".join(
        f'<li><a href="/repositories/{escape(r["name"])}">{escape(r["repository"])}</a>'
        f' — {r["file_count"]} files</li>' for r in rows)
    chart = _chart("Files per repository", [r["name"] for r in rows],
                   [float(r["file_count"]) for r in rows])
    return _layout("Repository Explorer",
                   form + chart + f"<ul>{links}</ul>" + _table(
                       rows, ["repository", "commit_sha", "commit_date", "file_count",
                              "size_kb", "stars", "license", "has_readme",
                              "has_tests", "has_ci", "manifest_sha256"]))


@app.get("/repositories/{name}", response_class=HTMLResponse)
def repository_detail(name: str) -> str:
    for r in data.repositories():
        if r["name"] == name:
            related_claims = [c for c in data.claims() if c.get("repository") == name]
            related_ev = [e for e in data.experiments() if e["repository"] == name]
            body = (f"<pre>{escape(json.dumps(r, indent=2, ensure_ascii=False))}</pre>"
                    "<h3>Claims</h3>" + _table(related_claims,
                                                ["claim_id", "verdict", "evidence_level", "description"])
                    + "<h3>Experiments</h3>" + _table(
                        related_ev, ["experiment_id", "claim_id", "status",
                                     "evidence_level", "timestamp"]))
            return _layout(f"Repository: {name}", body)
    raise HTTPException(status_code=404, detail="repository not found")


@app.get("/claims", response_class=HTMLResponse)
def claims_view(q: str = "", verdict: str = "", evidence_level: str = "",
                repository: str = "") -> str:
    rows_all = data.claims()
    rows = _filter(rows_all, q, verdict=verdict, evidence_level=evidence_level,
                   repository=repository)
    form = _search_form("/claims", q,
                        {"verdict": _options(rows_all, "verdict"),
                         "evidence_level": _options(rows_all, "evidence_level"),
                         "repository": _options(rows_all, "repository")},
                        {"verdict": verdict, "evidence_level": evidence_level,
                         "repository": repository})
    links = "".join(
        f'<li><a href="/claims/{escape(str(c.get("claim_id", "")))}">'
        f'{escape(str(c.get("claim_id", "")))}</a> — {escape(str(c.get("verdict", "")))}</li>'
        for c in rows)
    s = data.summary()
    return _layout("Claim Registry",
                   form + _counts_chart("Verdicts", s["claim_verdicts"], "pie")
                   + f"<ul>{links}</ul>" + _table(
                       rows, ["claim_id", "repository", "verdict", "evidence_level",
                              "description", "results", "limitations"]))


@app.get("/claims/{claim_id}", response_class=HTMLResponse)
def claim_detail(claim_id: str) -> str:
    for c in data.claims():
        if c.get("claim_id") == claim_id:
            ev = [e for e in data.experiments() if e["claim_id"] == claim_id]
            body = (f"<pre>{escape(json.dumps(c, indent=2, ensure_ascii=False))}</pre>"
                    "<h3>Evidence</h3>" + _table(
                        ev, ["experiment_id", "status", "evidence_level", "timestamp",
                             "limitations"]))
            return _layout(f"Claim: {claim_id}", body)
    raise HTTPException(status_code=404, detail="claim not found")


@app.get("/findings", response_class=HTMLResponse)
def findings_view(q: str = "", severity: str = "", repository: str = "") -> str:
    rows_all = data.findings()
    rows = _filter(rows_all, q, severity=severity, repository=repository)
    form = _search_form("/findings", q,
                        {"severity": _options(rows_all, "severity"),
                         "repository": _options(rows_all, "repository")},
                        {"severity": severity, "repository": repository})
    chart = _counts_chart("Findings by severity",
                          data.summary()["findings_by_severity"])
    return _layout("Audit Findings", form + chart + _table(
        rows, ["finding_id", "severity", "repository", "title", "basis"]))


@app.get("/benchmarks", response_class=HTMLResponse)
def benchmarks_view(q: str = "", repository: str = "", claim_id: str = "") -> str:
    rows_all = data.benchmarks()
    rows = _filter(rows_all, q, repository=repository, claim_id=claim_id)
    form = _search_form("/benchmarks", q,
                        {"repository": _options(rows_all, "repository"),
                         "claim_id": _options(rows_all, "claim_id")},
                        {"repository": repository, "claim_id": claim_id})
    top = sorted(rows, key=lambda r: abs(r["value"]), reverse=True)[:20]
    chart = _chart("Largest |metric| values (filtered)",
                   [f'{r["claim_id"]}:{r["metric"]}'[:60] for r in top],
                   [r["value"] for r in top])
    return _layout("Benchmark Center", form + chart + _table(
        rows, ["claim_id", "repository", "metric", "value", "status",
               "evidence_level", "timestamp"]))


@app.get("/experiments", response_class=HTMLResponse)
def experiments_view(q: str = "", status: str = "", evidence_level: str = "") -> str:
    rows_all = data.experiments()
    rows = _filter(rows_all, q, status=status, evidence_level=evidence_level)
    form = _search_form("/experiments", q,
                        {"status": _options(rows_all, "status"),
                         "evidence_level": _options(rows_all, "evidence_level")},
                        {"status": status, "evidence_level": evidence_level})
    s = data.summary()
    return _layout("Experiment Monitor",
                   form + _counts_chart("Status", s["status"])
                   + _counts_chart("Evidence levels", s["evidence_levels"])
                   + _table(rows, ["experiment_id", "claim_id", "repository", "command",
                                   "random_seed", "status", "evidence_level",
                                   "timestamp", "signed", "limitations"]))


@app.get("/evidence", response_class=HTMLResponse)
def evidence_view(q: str = "", status: str = "") -> str:
    rows_all = data.experiments()
    rows = _filter(rows_all, q, status=status)
    form = _search_form("/evidence", q, {"status": _options(rows_all, "status")},
                        {"status": status})
    links = "".join(
        f'<li><a href="/evidence/{escape(r["experiment_id"])}">'
        f'{escape(r["experiment_id"])}</a> {escape(str(r.get("claim_id") or "—"))} '
        f'{escape(str(r["record_hash"])[:16])}…</li>' for r in rows)
    sec = data.security()
    head = (f'<p>Records: {sec["ledger_records"]} · signed: '
            f'{sec["ledger_signed_records"]} · head hash: '
            f'<code>{escape(str(sec["ledger_head_hash"]))}</code></p>')
    return _layout("Evidence Ledger", form + head + f"<ul>{links}</ul>" + _table(
        rows, ["experiment_id", "claim_id", "repository", "status", "evidence_level",
               "timestamp", "record_hash", "prev_hash", "signed"]))


@app.get("/evidence/{experiment_id}", response_class=HTMLResponse)
def evidence_detail(experiment_id: str) -> str:
    for rec in data.ledger():
        if rec.get("experiment_id") == experiment_id:
            return _layout(f"Evidence: {experiment_id}",
                           f"<pre>{escape(json.dumps(rec, indent=2, ensure_ascii=False))}</pre>")
    raise HTTPException(status_code=404, detail="evidence record not found")


@app.get("/security", response_class=HTMLResponse)
def security_view() -> str:
    sec = data.security()
    body = (_counts_chart("Findings by severity", sec["findings_by_severity"])
            + _counts_chart("Findings by repository", sec["findings_by_repository"])
            + f"<pre>{escape(json.dumps(sec, indent=2, ensure_ascii=False))}</pre>"
            + _table(data.findings(),
                     ["finding_id", "severity", "repository", "title"]))
    return _layout("Security Center", body)


@app.get("/reports", response_class=HTMLResponse)
def reports_view(q: str = "") -> str:
    rows = _filter(data.reports(), q)
    form = _search_form("/reports", q, {}, {})
    links = "".join(
        f'<li><a href="/reports/{escape(r["name"])}">{escape(r["name"])}</a>'
        f' ({r["size_bytes"]} bytes)</li>' for r in rows)
    return _layout("Reports", form + f"<ul>{links}</ul>" + _table(
        rows, ["name", "size_bytes", "modified_epoch"]))


@app.get("/reports/{name}")
def report_download(name: str, _: None = Depends(require_token)) -> PlainTextResponse:
    text = data.report_text(name)
    if text is None:
        raise HTTPException(status_code=404, detail="report not found")
    return PlainTextResponse(text, media_type="text/markdown", headers={
        "Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/settings", response_class=HTMLResponse)
def settings_view() -> str:
    s = data.settings()
    body = (f"<pre>{escape(json.dumps(s, indent=2, ensure_ascii=False))}</pre>"
            "<p>Secrets are never shown here. Set <code>NIRL_API_TOKEN</code> in the "
            "environment (see .env.example) before exposing beyond localhost; "
            "restart to apply. Data sources are read-only files under the repo.</p>")
    return _layout("System Settings", body)


# ------------------------------------------------------------ V3 views (7)
def _json_block(payload: Any) -> str:
    return f"<pre>{escape(json.dumps(payload, indent=2, ensure_ascii=False, default=str))}</pre>"


@app.get("/claim-graph", response_class=HTMLResponse)
def claim_graph_view(q: str = "") -> str:
    graph = data.claim_graph()
    findings = graph.get("findings", {})
    counts = graph.get("counts", {})
    chart = _counts_chart("Nodes by type", counts.get("nodes_by_type", {}))
    rows = _filter([n for n in graph.get("nodes", []) if n.get("type") == "claim"], q)
    summary = {k: (len(v) if isinstance(v, list) else v)
               for k, v in findings.items()}
    body = (_search_form("/claim-graph", q, {}, {}) + chart
            + f"<p>Nodes: {counts.get('nodes', 0)} · edges: {counts.get('edges', 0)} "
              f"· source: evidence/claim-graph-v3.json / claims+ledger</p>"
            + "<h3>Traceability findings</h3>" + _json_block(summary)
            + _json_block(findings.get("missing_field_counts", {}))
            + "<h3>Claim nodes</h3>"
            + _table(rows, ["key", "repository", "status", "verdict",
                            "evidence_level", "missing_fields"]))
    return _layout("Claim Graph", body)


@app.get("/mathematical", response_class=HTMLResponse)
def mathematical_view() -> str:
    center = data.mathematical_center()
    body = (f"<p>Formal (Lean kernel-checked) proof status: "
            f"<b>{escape(str(center['formal_proof_status']))}</b> — "
            f"{escape(str(center['note']))}</p>"
            + _json_block({"capabilities": center["capabilities"],
                           "lean": center["lean"]})
            + "<h3>Mathematics / physics claims</h3>"
            + _table(center["claims"],
                     ["claim_id", "repository", "category", "verdict", "result"]))
    return _layout("Mathematical Center", body)


@app.get("/red-team", response_class=HTMLResponse)
def red_team_view() -> str:
    center = data.security_red_team()
    rt = center["red_team_exercises"]
    body = (f"<p>Red-team exercises: <b>{escape(rt['status'])}</b> — "
            f"{escape(rt['reason'])}</p>"
            + _counts_chart("Findings by severity",
                            center["security"]["findings_by_severity"])
            + "<h3>Security / crypto / stego claims</h3>"
            + _table(center["claims"],
                     ["claim_id", "repository", "category", "verdict", "result"])
            + "<h3>Findings</h3>"
            + _table(center["findings"],
                     ["finding_id", "severity", "repository", "title"]))
    return _layout("Security Red Team", body)


@app.get("/privacy", response_class=HTMLResponse)
def privacy_view() -> str:
    center = data.privacy_center()
    tests = center["dedicated_privacy_tests"]
    body = (f"<p>Dedicated privacy tests: <b>{escape(tests['status'])}</b> — "
            f"{escape(tests['reason'])}</p>"
            + "<h3>Privacy-related claims</h3>"
            + _table(center["claims"],
                     ["claim_id", "repository", "verdict", "result", "limitations"])
            + "<h3>Related findings</h3>"
            + _table(center["findings"],
                     ["finding_id", "severity", "repository", "title"]))
    return _layout("Privacy Center", body)


@app.get("/reproduction", response_class=HTMLResponse)
def reproduction_view() -> str:
    center = data.reproduction_center()
    indep = center["independent_reproduction"]
    body = (f"<p>Independent reproduction: <b>{escape(indep['status'])}</b> — "
            f"{escape(indep['reason'])}</p>"
            + _counts_chart("Evidence levels", center["evidence_levels"])
            + _json_block({k: center[k] for k in (
                "ledger_records", "signed_records", "status", "seeds",
                "missing_hash_counts", "reviewers")})
            + _table(center["experiments"],
                     ["experiment_id", "claim_id", "status", "evidence_level",
                      "random_seed", "timestamp", "signed"]))
    return _layout("Reproduction Center", body)


@app.get("/reviewers", response_class=HTMLResponse)
def reviewers_view() -> str:
    portal = data.reviewer_portal()
    body = (f"<p>Status: <b>{escape(str(portal.get('status')))}</b></p>"
            + _json_block(portal))
    return _layout("Reviewer Portal", body)


@app.get("/preregistration", response_class=HTMLResponse)
def preregistration_view() -> str:
    center = data.preregistration_center()
    body = (f"<p>Status: <b>{escape(str(center['status']))}</b></p>"
            + _json_block(center))
    return _layout("Preregistration Center", body)


# ---------------------------------------------------------------------- API
@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "nirl-dashboard", "version": "2.0.0"}


@app.get("/api/summary", dependencies=[Depends(require_token)])
def api_summary() -> dict[str, Any]:
    return data.summary()


@app.get("/api/repositories", dependencies=[Depends(require_token)])
def api_repositories(q: str = "", license: str = "") -> JSONResponse:  # noqa: A002
    return JSONResponse(_filter(data.repositories(), q, license=license))


@app.get("/api/repositories/{name}", dependencies=[Depends(require_token)])
def api_repository(name: str) -> dict[str, Any]:
    for r in data.repositories():
        if r["name"] == name:
            return {**r,
                    "claims": [c for c in data.claims() if c.get("repository") == name],
                    "experiments": [e for e in data.experiments()
                                    if e["repository"] == name],
                    "findings": [f for f in data.findings()
                                 if f["repository"] == name]}
    raise HTTPException(status_code=404, detail="repository not found")


@app.get("/api/claims", dependencies=[Depends(require_token)])
def api_claims(q: str = "", verdict: str = "", evidence_level: str = "",
               repository: str = "") -> JSONResponse:
    return JSONResponse(_filter(data.claims(), q, verdict=verdict,
                                evidence_level=evidence_level, repository=repository))


@app.get("/api/claims/{claim_id}", dependencies=[Depends(require_token)])
def api_claim(claim_id: str) -> dict[str, Any]:
    for c in data.claims():
        if c.get("claim_id") == claim_id:
            return {**c, "evidence": [e for e in data.experiments()
                                      if e["claim_id"] == claim_id]}
    raise HTTPException(status_code=404, detail="claim not found")


@app.get("/api/findings", dependencies=[Depends(require_token)])
def api_findings(q: str = "", severity: str = "", repository: str = "") -> JSONResponse:
    return JSONResponse(_filter(data.findings(), q, severity=severity,
                                repository=repository))


@app.get("/api/benchmarks", dependencies=[Depends(require_token)])
def api_benchmarks(q: str = "", repository: str = "", claim_id: str = "",
                   limit: int = Query(default=1000, ge=1, le=10000)) -> JSONResponse:
    rows = _filter(data.benchmarks(), q, repository=repository, claim_id=claim_id)
    return JSONResponse(rows[:limit])


@app.get("/api/experiments", dependencies=[Depends(require_token)])
def api_experiments(q: str = "", status: str = "",
                    evidence_level: str = "") -> JSONResponse:
    return JSONResponse(_filter(data.experiments(), q, status=status,
                                evidence_level=evidence_level))


@app.get("/api/evidence", dependencies=[Depends(require_token)])
def api_evidence(q: str = "", status: str = "") -> JSONResponse:
    return JSONResponse(_filter(data.ledger(), q, status=status))


@app.get("/api/evidence/{experiment_id}", dependencies=[Depends(require_token)])
def api_evidence_one(experiment_id: str) -> dict[str, Any]:
    for rec in data.ledger():
        if rec.get("experiment_id") == experiment_id:
            return rec
    raise HTTPException(status_code=404, detail="evidence record not found")


@app.get("/api/security", dependencies=[Depends(require_token)])
def api_security() -> dict[str, Any]:
    return data.security()


@app.get("/api/reports", dependencies=[Depends(require_token)])
def api_reports(q: str = "") -> JSONResponse:
    return JSONResponse(_filter(data.reports(), q))


@app.get("/api/settings", dependencies=[Depends(require_token)])
def api_settings() -> dict[str, Any]:
    return data.settings()


@app.get("/api/charts/{name}", dependencies=[Depends(require_token)])
def api_chart(name: str) -> dict[str, Any]:
    """Chart-ready series for clients (Android/PC) that render natively."""
    s = data.summary()
    series = {
        "claim_verdicts": s["claim_verdicts"],
        "findings_by_severity": s["findings_by_severity"],
        "status": s["status"],
        "evidence_levels": s["evidence_levels"],
        "repository_files": {r["name"]: r["file_count"]
                             for r in data.repositories()},
    }
    if name not in series:
        raise HTTPException(status_code=404,
                            detail=f"unknown chart; choose from {sorted(series)}")
    counts = series[name]
    return {"chart": name, "labels": list(counts), "values": list(counts.values())}


# ------------------------------------------------------------- V3 API (new)
@app.get("/api/claims-v3", dependencies=[Depends(require_token)])
def api_claims_v3(q: str = "", status: str = "", verdict: str = "") -> JSONResponse:
    return JSONResponse(_filter(data.claims_v3(), q, status=status,
                                verdict=verdict))


@app.get("/api/claim-graph", dependencies=[Depends(require_token)])
def api_claim_graph() -> dict[str, Any]:
    return data.claim_graph()


@app.get("/api/mathematical", dependencies=[Depends(require_token)])
def api_mathematical() -> dict[str, Any]:
    return data.mathematical_center()


@app.get("/api/red-team", dependencies=[Depends(require_token)])
def api_red_team() -> dict[str, Any]:
    return data.security_red_team()


@app.get("/api/privacy", dependencies=[Depends(require_token)])
def api_privacy() -> dict[str, Any]:
    return data.privacy_center()


@app.get("/api/reproduction", dependencies=[Depends(require_token)])
def api_reproduction() -> dict[str, Any]:
    return data.reproduction_center()


@app.get("/api/reviewers", dependencies=[Depends(require_token)])
def api_reviewers() -> dict[str, Any]:
    return data.reviewer_portal()


@app.get("/api/preregistration", dependencies=[Depends(require_token)])
def api_preregistration() -> dict[str, Any]:
    return data.preregistration_center()


@app.get("/api/export/{dataset}.{fmt}", dependencies=[Depends(require_token)])
def api_export(dataset: str, fmt: str, request: Request) -> Response:
    if dataset not in data.DATASETS or fmt not in ("json", "csv"):
        raise HTTPException(status_code=404, detail="unknown dataset or format")
    rows: list[dict[str, Any]] = data.DATASETS[dataset]()
    q = request.query_params.get("q", "")
    if q:
        rows = _filter(rows, q)
    if fmt == "json":
        return Response(json.dumps(rows, indent=2, ensure_ascii=False),
                        media_type="application/json", headers={
                            "Content-Disposition":
                            f'attachment; filename="nirl-{dataset}.json"'})
    buf = io.StringIO()
    fields = sorted({k for r in rows for k in r}) or ["empty"]
    writer = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        writer.writerow({k: (json.dumps(v, ensure_ascii=False)
                             if isinstance(v, (dict, list)) else v)
                         for k, v in r.items()})
    return Response(buf.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="nirl-{dataset}.csv"'})
