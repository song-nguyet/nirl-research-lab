"""Pydantic request schemas (responses are plain dicts from services)."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from ..services.services import validate_name


class RepositoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    full_name: str | None = Field(default=None, max_length=256)
    url: str | None = Field(default=None, max_length=512)
    description: str | None = Field(default=None, max_length=4000)
    default_branch: str | None = Field(default=None, max_length=128)
    license: str | None = Field(default=None, max_length=128)
    language: str | None = Field(default=None, max_length=64)

    @field_validator("name")
    @classmethod
    def _name_ok(cls, v: str) -> str:
        return validate_name(v.strip())

    @field_validator("url")
    @classmethod
    def _url_ok(cls, v: str | None) -> str | None:
        if v is not None and not v.startswith(("https://", "http://")):
            raise ValueError("url must start with http:// or https://")
        return v


class ScanRequest(BaseModel):
    # Optional repo-relative directory to inventory; omitted = reseed scan.json.
    path: str | None = Field(default=None, max_length=1024)


class ClaimCreate(BaseModel):
    claim_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9][A-Za-z0-9._\-]*$")
    description: str = Field(min_length=1, max_length=4000)
    repository: str | None = Field(default=None, max_length=256)
    commit: str | None = Field(default=None, max_length=64)
    methodology: str | None = Field(default=None, max_length=4000)
    baselines: list[str] | None = None
    dataset: str | None = Field(default=None, max_length=1000)
    results: str | None = Field(default=None, max_length=4000)
    limitations: str | None = Field(default=None, max_length=4000)
    verdict: str | None = Field(default=None, max_length=64)
    evidence_level: str | None = Field(default=None, pattern=r"^E[0-4]$")


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=256)
    claim_id: str | None = Field(default=None, max_length=128)
    repository: str | None = Field(default=None, max_length=256)
    command: str | None = Field(default=None, max_length=2000)
    config: dict | None = None
    random_seed: int | None = None
    timeout_seconds: float = Field(default=60.0, gt=0, le=3600)

    @field_validator("name")
    @classmethod
    def _name_ok(cls, v: str) -> str:
        if ".." in v or "/" in v or "\\" in v or "\x00" in v:
            raise ValueError("invalid experiment name")
        return v.strip()


class BenchmarkRunRequest(BaseModel):
    name: str = Field(default="sha256-throughput", min_length=1, max_length=256)
    iterations: int = Field(default=2000, ge=1, le=200_000)

    @field_validator("name")
    @classmethod
    def _name_ok(cls, v: str) -> str:
        return validate_name(v.strip())


class EvidenceVerifyRequest(BaseModel):
    # Optional repo-relative ledger path; default evidence/ledger/ledger.jsonl.
    path: str | None = Field(default=None, max_length=1024)


class ReportGenerateRequest(BaseModel):
    title: str = Field(default="NIRL Overall Report", min_length=1, max_length=512)
    report_type: str = Field(default="overall", max_length=64,
                             pattern=r"^[A-Za-z0-9_\-]+$")
