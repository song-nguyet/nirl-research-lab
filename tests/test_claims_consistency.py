"""evidence/claims.json and claims-v31.json must agree per claim.

Regression test for the 2026-12-31 review finding: claims.json counted
10 CONFIRMED / 8 REJECTED / 4 INCONCLUSIVE while claims-v31.json counted
10 PASS / 8 FAIL / 3 INCONCLUSIVE / 1 NOT_RUN, because POCKET-APK-DEVICE
was INCONCLUSIVE in one file and NOT_RUN in the other (NOT_RUN is correct:
no device run was ever performed).
"""
import collections
import json
from pathlib import Path

ROOT = Path(__file__).parent.parent
VERDICT_TO_STATUS = {"CONFIRMED": "PASS", "REJECTED": "FAIL",
                     "INCONCLUSIVE": "INCONCLUSIVE", "NOT_RUN": "NOT_RUN"}


def test_claims_files_agree():
    legacy = json.loads((ROOT / "evidence/claims.json").read_text())
    v31 = json.loads(
        (ROOT / "nirl/claim_intelligence/claims-v31.json").read_text())["claims"]
    legacy_by_id = {c["claim_id"]: c for c in legacy}
    v31_by_id = {c["claim_id"]: c for c in v31}
    assert set(legacy_by_id) == set(v31_by_id)
    for claim_id, rec in legacy_by_id.items():
        assert VERDICT_TO_STATUS[rec["verdict"]] == v31_by_id[claim_id]["status"], claim_id
        assert rec["verdict"] == rec["status"], claim_id
    counts = collections.Counter(c["verdict"] for c in legacy)
    assert counts == {"CONFIRMED": 10, "REJECTED": 8,
                      "INCONCLUSIVE": 3, "NOT_RUN": 1}
