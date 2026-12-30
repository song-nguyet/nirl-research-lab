"""NIRL v3.1 policies: evidence, security, review.

The markdown files in this package are the policy text; ``POLICY_RULES``
mirrors the machine-checkable core so code and tests can assert the same
rules the documents state. If they ever disagree, the markdown wins and
this dict is a bug.
"""
from __future__ import annotations

from pathlib import Path

POLICY_FILES = ("evidence.md", "security.md", "review.md")

POLICY_RULES = {
    "evidence": {
        "levels": ["E0", "E1", "E2", "E3", "E4"],
        "never_pass_without_running": True,
        "failed_results_never_deleted": True,
        "author_run_is_not_independent_reproduction": True,
        "unknown_fields_are_null_never_invented": True,
        "pass_requires_preregistered_criteria_all_met": True,
    },
    "security": {
        "untrusted_code_runs_only_in_sandbox": True,
        "sandbox_fail_closed": True,
        "no_network_by_default": True,
        "secrets_never_in_repo_or_ledger": True,
        "signing_keys_out_of_git": True,
        "unauthenticated_default_is_a_finding": True,
    },
    "review": {
        "domain_required_reviewers_must_sign_off": True,
        "conflict_of_interest_declared": True,
        "reviewer_records_kept_with_claim": True,
        "verdict_without_evidence_record_is_invalid": True,
    },
}


def policy_text(name: str) -> str:
    if name not in POLICY_FILES:
        raise KeyError(f"unknown policy {name!r}; expected one of {POLICY_FILES}")
    return (Path(__file__).parent / name).read_text(encoding="utf-8")


__all__ = ["POLICY_FILES", "POLICY_RULES", "policy_text"]
