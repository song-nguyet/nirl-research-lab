"""Report generator: 12-section repository reports (spec 12) + overall NIRL report."""
SECTIONS = ["Executive Summary","Architecture Review","Source Code Review",
 "Mathematical Review","Security Review","Scientific Claims","Benchmark Results",
 "Reproduction Results","Evidence Ledger","Limitations","Recommendations","Final Verdict"]

def repo_report(repo, scan=None, claims=None, evidence=None, audit_notes=""):
    claims = claims or []; evidence = evidence or []
    lines = [f"# NIRL Audit Report — {repo}", ""]
    body = {
      "Executive Summary": (f"Repository `{repo}` audited by NIRL (independent lab). "
        + (f"Commit `{scan['commit_sha'][:12]}` ({scan['commit_date']}), {scan['file_count']} files, "
           f"license {scan.get('license')}, manifest SHA-256 `{scan['manifest']['manifest_sha256'][:16]}…`. " if scan else "Scan data not yet recorded. ")
        + f"{len(claims)} registered claims, {len(evidence)} evidence records."),
      "Architecture Review": audit_notes or "See audits/ for the round-1 architecture notes; deep architecture audit pending (NOT_RUN).",
      "Source Code Review": (f"README: {scan['has_readme']}, tests present: {scan['has_tests']}, CI: {scan['has_ci']}, "
        f"extensions: {scan['extensions']}." if scan else "NOT_RUN"),
      "Mathematical Review": "See claim registry and mathematical audit; unverified claims stay INCONCLUSIVE.",
      "Security Review": "See FINDINGS.md and security audit module output.",
      "Scientific Claims": "\n".join(
        f"- `{c['claim_id']}` [{c.get('status') or c.get('verdict','INCONCLUSIVE')}] {c.get('claim_description') or c.get('description','')}" for c in claims) or "No claims registered yet.",
      "Benchmark Results": "\n".join(
        f"- {e['experiment_id']} [{e['evidence_level']}/{e['status']}] {str(e.get('raw_result'))[:160]}"
        for e in evidence if e.get("raw_result")) or "No benchmark evidence yet (NOT_RUN).",
      "Reproduction Results": "Author-run results are never labelled independent reproduction (spec rule). E4 requires a third party.",
      "Evidence Ledger": f"{len(evidence)} records in evidence/ledger/ledger.jsonl (hash-chained, Ed25519-signed).",
      "Limitations": "Round-1 audit; see audits/ file for this repository. Failed results are preserved, never deleted.",
      "Recommendations": "See FINDINGS.md severity table; fix Critical/High findings before private-data use.",
      "Final Verdict": "INCONCLUSIVE unless every claim above carries PASS evidence at E2 or higher.",
    }
    for i, s in enumerate(SECTIONS, 1):
        lines += [f"## {i}. {s}", "", body[s], ""]
    return "\n".join(lines)

def overall_report(scans, claims, evidence, findings_md=""):
    by_status, by_level = {}, {}
    for e in evidence:
        by_status[e["status"]] = by_status.get(e["status"],0)+1
        by_level[e["evidence_level"]] = by_level.get(e["evidence_level"],0)+1
    lines = ["# NIRL Overall Research Report", "",
      f"- Repositories scanned: {len(scans)}",
      f"- Registered claims: {len(claims)}",
      f"- Evidence records: {len(evidence)}",
      f"- Status distribution: {by_status}",
      f"- Evidence levels E0–E4: {by_level}", "",
      "## Repositories", ""]
    for s in scans:
        lines.append(f"- `{s['repository']}` commit `{s['commit_sha'][:12]}` {s['commit_date']} "
                     f"files={s['file_count']} tests={s['has_tests']} ci={s['has_ci']}")
    lines += ["", "## Findings summary", "", findings_md[:6000] or "See FINDINGS.md."]
    return "\n".join(lines)

# --- NIRL V2: HTML / JSON / PDF rendering of the same 12-section report ---
import html as _html
import json as _json


def report_dict(repo, scan=None, claims=None, evidence=None, audit_notes=""):
    """Structured (JSON-serialisable) form of repo_report."""
    claims = claims or []
    evidence = evidence or []
    md = repo_report(repo, scan, claims, evidence, audit_notes)
    sections = {}
    current = None
    for line in md.splitlines():
        if line.startswith("## "):
            current = line[3:].split(". ", 1)[-1]
            sections[current] = []
        elif current:
            sections[current].append(line)
    return {"repository": repo, "format_version": 2,
            "commit_sha": (scan or {}).get("commit_sha"),
            "claims": [{k: c.get(k) for k in
                        ("claim_id", "status", "verdict", "claim_title",
                         "description", "result", "results", "confidence",
                         "limitations")} for c in claims],
            "evidence": [{"experiment_id": e.get("experiment_id"),
                          "claim_id": e.get("claim_id"),
                          "status": e.get("status"),
                          "evidence_level": e.get("evidence_level")}
                         for e in evidence],
            "sections": {k: "\n".join(v).strip() for k, v in sections.items()}}


def report_json(repo, scan=None, claims=None, evidence=None, audit_notes=""):
    return _json.dumps(report_dict(repo, scan, claims, evidence, audit_notes),
                       indent=2, ensure_ascii=False)


def report_html(repo, scan=None, claims=None, evidence=None, audit_notes=""):
    d = report_dict(repo, scan, claims, evidence, audit_notes)
    parts = ["<!DOCTYPE html>", '<html lang="vi"><head><meta charset="utf-8">',
             f"<title>NIRL Audit Report — {_html.escape(repo)}</title>",
             "<style>body{font-family:sans-serif;max-width:900px;margin:2em auto;"
             "padding:0 1em;line-height:1.5}pre{white-space:pre-wrap}</style>",
             "</head><body>",
             f"<h1>NIRL Audit Report — {_html.escape(repo)}</h1>"]
    for i, name in enumerate(SECTIONS, 1):
        body = _html.escape(d["sections"].get(name, ""))
        parts.append(f"<h2>{i}. {_html.escape(name)}</h2><pre>{body}</pre>")
    parts.append("</body></html>")
    return "\n".join(parts)


def _pdf_escape(text):
    return text.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")


def report_pdf_bytes(repo, scan=None, claims=None, evidence=None, audit_notes=""):
    """Minimal pure-Python PDF (no external library).

    Honest limits: single built-in Helvetica font, Latin-1 text only
    (non-Latin-1 characters are replaced with '?'), no images/tables.
    It is a readable archival rendering, not a typeset document.
    """
    md = repo_report(repo, scan, claims, evidence, audit_notes)
    lines = []
    for raw in md.splitlines():
        text = raw.encode("latin-1", "replace").decode("latin-1")
        while len(text) > 95:
            lines.append(text[:95])
            text = text[95:]
        lines.append(text)
    pages = [lines[i:i + 48] for i in range(0, len(lines), 48)] or [[]]
    objects = []  # (id, bytes)

    def obj(body):
        objects.append(body if isinstance(body, bytes) else body.encode("latin-1"))
        return len(objects)

    font_id = obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids = []
    content_ids = []
    for page in pages:
        stream = ["BT /F1 10 Tf 40 800 Td 14 TL"]
        for line in page:
            stream.append(f"({_pdf_escape(line)}) Tj T*")
        stream.append("ET")
        data = "\n".join(stream).encode("latin-1")
        content_ids.append(obj(b"<< /Length %d >>\nstream\n" % len(data)
                               + data + b"\nendstream"))
    pages_placeholder = len(objects) + len(pages) + 1
    for cid in content_ids:
        page_ids.append(obj(f"<< /Type /Page /Parent {pages_placeholder} 0 R "
                            f"/MediaBox [0 0 595 842] /Contents {cid} 0 R "
                            f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>"))
    kids = " ".join(f"{i} 0 R" for i in page_ids)
    pages_id = obj(f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>")
    assert pages_id == pages_placeholder
    catalog_id = obj(f"<< /Type /Catalog /Pages {pages_id} 0 R >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    return bytes(out)


def write_reports(repo, out_dir, scan=None, claims=None, evidence=None,
                  audit_notes=""):
    """Write .md/.html/.json/.pdf for one repo; return {format: path}."""
    from pathlib import Path
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}
    (out / f"{repo}.md").write_text(
        repo_report(repo, scan, claims, evidence, audit_notes))
    (out / f"{repo}.html").write_text(
        report_html(repo, scan, claims, evidence, audit_notes))
    (out / f"{repo}.json").write_text(
        report_json(repo, scan, claims, evidence, audit_notes))
    (out / f"{repo}.pdf").write_bytes(
        report_pdf_bytes(repo, scan, claims, evidence, audit_notes))
    for ext in ("md", "html", "json", "pdf"):
        paths[ext] = str(out / f"{repo}.{ext}")
    return paths
