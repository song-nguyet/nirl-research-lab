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
        f"- `{c['claim_id']}` [{c.get('verdict','INCONCLUSIVE')}] {c['description']}" for c in claims) or "No claims registered yet.",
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
