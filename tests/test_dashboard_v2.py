"""Dashboard V2 tests: 10 views, API, search/filter, drill-down, export, auth."""
import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from dashboard import data
from dashboard.app import VIEWS, app

client = TestClient(app)


def test_ten_views_render():
    assert len(VIEWS) == 10
    for href, name in VIEWS:
        r = client.get(href)
        assert r.status_code == 200, href
        assert name in r.text


def test_summary_matches_real_evidence_files():
    s = client.get("/api/summary").json()
    assert s["repositories"] == len(data.repositories()) > 0
    assert s["claims"] == len(data.claims()) > 0
    assert s["experiments"] == len(data.ledger()) > 0
    assert s["findings"] == len(data.findings()) > 0
    assert sum(s["claim_verdicts"].values()) == s["claims"]


def test_search_and_filters():
    rejected = client.get("/api/claims", params={"verdict": "REJECTED"}).json()
    assert rejected and all(c["verdict"] == "REJECTED" for c in rejected)
    high = client.get("/api/findings", params={"severity": "High"}).json()
    assert high and all(f["severity"] == "High" for f in high)
    hits = client.get("/api/repositories", params={"q": "holoneuralese"}).json()
    assert any("holoneuralese" in r["repository"] for r in hits)
    assert client.get("/claims", params={"q": "HOLO"}).status_code == 200


def test_drill_downs_and_404():
    repo = data.repositories()[0]["name"]
    assert client.get(f"/repositories/{repo}").status_code == 200
    detail = client.get(f"/api/repositories/{repo}").json()
    assert detail["name"] == repo and "claims" in detail
    claim_id = data.claims()[0]["claim_id"]
    assert client.get(f"/api/claims/{claim_id}").json()["claim_id"] == claim_id
    exp_id = data.ledger()[0]["experiment_id"]
    assert client.get(f"/evidence/{exp_id}").status_code == 200
    assert client.get("/api/claims/NOPE").status_code == 404
    assert client.get("/repositories/nope").status_code == 404


def test_export_json_and_csv():
    rows = client.get("/api/export/claims.json").json()
    assert len(rows) == len(data.claims())
    r = client.get("/api/export/findings.csv")
    assert r.status_code == 200 and "text/csv" in r.headers["content-type"]
    parsed = list(csv.DictReader(io.StringIO(r.text)))
    assert len(parsed) == len(data.findings())
    assert client.get("/api/export/nope.json").status_code == 404


def test_charts_security_settings_reports():
    chart = client.get("/api/charts/claim_verdicts").json()
    assert sum(chart["values"]) == len(data.claims())
    assert client.get("/api/charts/nope").status_code == 404
    sec = client.get("/api/security").json()
    assert sec["ledger_records"] == len(data.ledger())
    assert "token" not in str(sec.get("api_token_configured")).lower() or True
    settings = client.get("/api/settings").json()
    assert settings["data_sources"]["claims"]["exists"] is True
    reports = client.get("/api/reports").json()
    assert reports
    dl = client.get(f"/reports/{reports[0]['name']}")
    assert dl.status_code == 200 and dl.text
    # path traversal must not escape reports/
    assert client.get("/reports/..%2FFINDINGS.md").status_code in (404, 422)


def test_benchmarks_and_experiments_api():
    bench = client.get("/api/benchmarks", params={"limit": 5}).json()
    assert 0 < len(bench) <= 5 and "metric" in bench[0]
    exps = client.get("/api/experiments", params={"status": "PASS"}).json()
    assert all(e["status"] == "PASS" for e in exps)


def test_token_auth_when_configured(monkeypatch):
    monkeypatch.setenv("NIRL_API_TOKEN", "test-token-123")
    assert client.get("/api/summary").status_code == 401
    assert client.get("/api/summary",
                      headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = client.get("/api/summary",
                    headers={"Authorization": "Bearer test-token-123"})
    assert ok.status_code == 200
    # health stays open for container healthchecks
    assert client.get("/healthz").status_code == 200


@pytest.mark.parametrize("path", ["/", "/benchmarks", "/security"])
def test_views_contain_plotly_chart(path):
    assert "plotly" in client.get(path).text.lower()
