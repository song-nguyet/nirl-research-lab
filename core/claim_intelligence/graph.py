"""Claim graph W1 + claim-to-code traceability (NIRL v3).

Nodes: claim, repo, commit, source_file, test, protocol, dataset, model,
experiment, evidence, verdict. Edges are typed relations between them.
The graph is built only from records that exist (claims.json, ledger,
scan manifest, and claim_id mentions found in this repo's tests/benchmarks);
anything absent becomes a finding, never a fabricated node.

Run:  python -m core.claim_intelligence.graph   # writes evidence/claim-graph-v3.json
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .schema import ClaimV3, migrate_v2_claims

NODE_TYPES = ("claim", "repo", "commit", "source_file", "test", "protocol",
              "dataset", "model", "experiment", "evidence", "verdict")


class ClaimGraph:
    def __init__(self) -> None:
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: list[dict[str, str]] = []
        self._edge_keys: set[tuple[str, str, str]] = set()

    def add_node(self, node_type: str, key: str, **attrs: Any) -> str:
        if node_type not in NODE_TYPES:
            raise ValueError(f"unknown node type {node_type!r}")
        node_id = f"{node_type}:{key}"
        node = self.nodes.setdefault(node_id, {"id": node_id, "type": node_type,
                                               "key": key})
        node.update({k: v for k, v in attrs.items() if v is not None})
        return node_id

    def add_edge(self, src: str, relation: str, dst: str) -> None:
        key = (src, relation, dst)
        if key not in self._edge_keys:
            self._edge_keys.add(key)
            self.edges.append({"source": src, "relation": relation, "target": dst})

    def neighbours(self, node_id: str, relation: str | None = None) -> list[str]:
        return [e["target"] for e in self.edges if e["source"] == node_id
                and (relation is None or e["relation"] == relation)]

    def to_dict(self, findings: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "schema": "nirl-claim-graph-v3",
            "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "node_types": list(NODE_TYPES),
            "counts": {
                "nodes": len(self.nodes), "edges": len(self.edges),
                "nodes_by_type": dict(Counter(n["type"]
                                              for n in self.nodes.values())),
            },
            "nodes": [self.nodes[k] for k in sorted(self.nodes)],
            "edges": sorted(self.edges,
                            key=lambda e: (e["source"], e["relation"], e["target"])),
            "findings": findings or {},
        }


def find_claim_code_references(root: Path, claim_ids: Iterable[str],
                               subdirs: tuple[str, ...] = ("tests", "benchmarks",
                                                           "core", "audit")
                               ) -> dict[str, list[str]]:
    """claim_id -> repo-relative files mentioning it (real traceability)."""
    ids = list(claim_ids)
    refs: dict[str, list[str]] = {cid: [] for cid in ids}
    for sub in subdirs:
        base = root / sub
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for cid in ids:
                if cid in text:
                    refs[cid].append(str(path.relative_to(root)))
    return refs


def build_claim_graph(claims: list[ClaimV3],
                      ledger: list[dict[str, Any]] | None = None,
                      current_commits: dict[str, str] | None = None,
                      code_refs: dict[str, list[str]] | None = None,
                      ) -> tuple[ClaimGraph, dict[str, Any]]:
    """Build graph + traceability findings.

    current_commits: repo short-name -> latest scanned commit SHA; a claim
    pinned to a different commit is flagged stale (result may not describe
    current code). code_refs: claim_id -> files (see finder above).
    """
    ledger = ledger or []
    current_commits = current_commits or {}
    code_refs = code_refs or {}
    g = ClaimGraph()
    claim_ids = {c.claim_id for c in claims}
    experiments_by_claim: dict[str, list[dict[str, Any]]] = {}
    for rec in ledger:
        experiments_by_claim.setdefault(str(rec.get("claim_id", "")), []).append(rec)

    findings: dict[str, Any] = {
        "claims_without_implementation": [],   # no source_file traced
        "claims_without_test": [],             # no test/benchmark file mentions it
        "claims_without_evidence": [],         # no ledger experiment
        "claims_without_protocol": [],
        "stale_commit_claims": [],             # claim commit != scanned commit
        "orphan_experiments": [],              # ledger claim_id not in registry
        "missing_field_counts": {},
    }
    missing_counter: Counter[str] = Counter()

    for claim in claims:
        cid = claim.claim_id
        claim_node = g.add_node(
            "claim", cid, repository=claim.repository, status=claim.status,
            verdict=claim.verdict, evidence_level=claim.evidence_level,
            original_claim=claim.original_claim,
            missing_fields=claim.compute_missing())
        missing_counter.update(claim.compute_missing())
        repo_node = g.add_node("repo", claim.repository)
        g.add_edge(claim_node, "belongs_to_repo", repo_node)
        if claim.repository_commit:
            commit_node = g.add_node("commit", claim.repository_commit,
                                     repository=claim.repository)
            g.add_edge(claim_node, "pinned_to_commit", commit_node)
            g.add_edge(repo_node, "has_commit", commit_node)
            current = current_commits.get(claim.repository)
            if current and current != claim.repository_commit:
                findings["stale_commit_claims"].append({
                    "claim_id": cid, "repository": claim.repository,
                    "claim_commit": claim.repository_commit,
                    "current_commit": current})
        if claim.source_file:
            sf = g.add_node("source_file",
                            f"{claim.repository}/{claim.source_file}",
                            line=claim.source_line)
            g.add_edge(claim_node, "implemented_in", sf)
        else:
            findings["claims_without_implementation"].append(cid)
        refs = code_refs.get(cid, [])
        test_refs = [r for r in refs if r.startswith(("tests/", "benchmarks/"))]
        for ref in refs:
            node = g.add_node("test", ref)
            g.add_edge(claim_node, "checked_by", node)
        if not test_refs:
            findings["claims_without_test"].append(cid)
        if claim.protocol_id:
            proto = g.add_node("protocol", claim.protocol_id)
            g.add_edge(claim_node, "tested_under_protocol", proto)
        else:
            findings["claims_without_protocol"].append(cid)
        if claim.dataset_hash:
            g.add_edge(claim_node, "uses_dataset",
                       g.add_node("dataset", claim.dataset_hash))
        if claim.model_hash:
            g.add_edge(claim_node, "uses_model",
                       g.add_node("model", claim.model_hash))
        verdict_node = g.add_node("verdict", f"{cid}={claim.verdict}",
                                  verdict=claim.verdict, status=claim.status,
                                  reviewer=claim.reviewer)
        g.add_edge(claim_node, "has_verdict", verdict_node)
        if not experiments_by_claim.get(cid):
            findings["claims_without_evidence"].append(cid)

    for rec in ledger:
        cid = str(rec.get("claim_id", ""))
        exp_id = str(rec.get("experiment_id", ""))
        exp_node = g.add_node("experiment", exp_id, claim_id=cid,
                              status=rec.get("status"),
                              evidence_level=rec.get("evidence_level"),
                              timestamp=rec.get("timestamp"),
                              command=rec.get("command"))
        ev_node = g.add_node("evidence", str(rec.get("record_hash") or exp_id),
                             experiment_id=exp_id,
                             signed=bool(rec.get("signature")))
        g.add_edge(exp_node, "recorded_as_evidence", ev_node)
        if cid in claim_ids:
            g.add_edge(f"claim:{cid}", "tested_by_experiment", exp_node)
            g.add_edge(exp_node, "supports_verdict", f"verdict:{cid}="
                       + next(c.verdict for c in claims if c.claim_id == cid))
        elif rec.get("claim_id") is None:
            findings.setdefault("experiments_without_claim", []).append(
                {"experiment_id": exp_id, "claim_id": None})
        else:
            findings["orphan_experiments"].append(
                {"experiment_id": exp_id, "claim_id": cid})
        for field_name, node_type in (("dataset_hash", "dataset"),
                                      ("model_hash", "model"),
                                      ("commit_sha", "commit")):
            if rec.get(field_name):
                g.add_edge(exp_node, f"uses_{node_type}",
                           g.add_node(node_type, str(rec[field_name])))

    findings["missing_field_counts"] = dict(sorted(missing_counter.items()))
    for key in ("claims_without_implementation", "claims_without_test",
                "claims_without_evidence", "claims_without_protocol"):
        findings[key] = sorted(findings[key])
    return g, findings


def build_from_repo(root: str | Path) -> dict[str, Any]:
    """Build the graph from the real evidence files under ``root`` (read-only
    except for the explicit export in main())."""
    root = Path(root)
    v2 = json.loads((root / "evidence" / "claims.json").read_text(encoding="utf-8"))
    claims = migrate_v2_claims(v2 if isinstance(v2, list) else v2.get("claims", []))
    ledger = []
    ledger_path = root / "evidence" / "ledger" / "ledger.jsonl"
    if ledger_path.exists():
        for line in ledger_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    ledger.append(json.loads(line))
                except ValueError:
                    continue
    current: dict[str, str] = {}
    scan_path = root / "evidence" / "manifests" / "scan.json"
    if scan_path.exists():
        scan = json.loads(scan_path.read_text(encoding="utf-8"))
        for entry in scan.get("scanned", []):
            name = str(entry.get("repository", "")).split("/")[-1]
            if name and entry.get("commit_sha"):
                current[name] = entry["commit_sha"]
    refs = find_claim_code_references(root, [c.claim_id for c in claims])
    graph, findings = build_claim_graph(claims, ledger, current, refs)
    out = graph.to_dict(findings)
    out["source"] = {"claims": "evidence/claims.json (read-only)",
                     "ledger_records": len(ledger),
                     "scanned_repositories": len(current)}
    return out


def export_graph(root: str | Path, out_path: str | Path | None = None) -> Path:
    root = Path(root)
    out_path = Path(out_path) if out_path else root / "evidence" / "claim-graph-v3.json"
    out_path.write_text(json.dumps(build_from_repo(root), indent=2,
                                   ensure_ascii=False), encoding="utf-8")
    return out_path


if __name__ == "__main__":
    repo_root = Path(__file__).resolve().parents[2]
    written = export_graph(repo_root)
    data = json.loads(written.read_text(encoding="utf-8"))
    print(f"wrote {written}: {data['counts']}")
    for key, value in data["findings"].items():
        print(f"  {key}: {len(value) if hasattr(value, '__len__') else value}")
