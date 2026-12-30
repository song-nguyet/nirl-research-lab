"""Control plane (NIRL v3.1): project / claim / experiment scheduling and
review-workflow orchestration over the existing modules.

State machines are explicit and illegal transitions raise. Experiment
execution is delegated to a caller-supplied runner (e.g. the v3.0 sandbox
runner); the control plane itself never executes untrusted code and never
appends to the evidence ledger.
"""
from __future__ import annotations

import heapq
import itertools
import time
import uuid
from dataclasses import dataclass, field

PROJECT_STATES = {"draft", "active", "paused", "archived"}
CLAIM_STATES = {"proposed", "preregistered", "testing", "under_review",
                "confirmed", "rejected", "inconclusive", "retracted"}
EXPERIMENT_STATES = {"queued", "scheduled", "running", "passed", "failed",
                     "inconclusive", "not_run", "cancelled"}
_TRANSITIONS = {
    "claim": {"proposed": {"preregistered", "retracted"},
              "preregistered": {"testing", "retracted"},
              "testing": {"under_review", "retracted"},
              "under_review": {"confirmed", "rejected", "inconclusive", "testing"},
              "confirmed": {"retracted"}, "rejected": {"retracted"},
              "inconclusive": {"testing", "retracted"}, "retracted": set()},
    "experiment": {"queued": {"scheduled", "cancelled"},
                   "scheduled": {"running", "cancelled"},
                   "running": {"passed", "failed", "inconclusive", "not_run"},
                   "passed": set(), "failed": {"queued"},
                   "inconclusive": {"queued"}, "not_run": {"queued"},
                   "cancelled": set()},
    "project": {"draft": {"active", "archived"}, "active": {"paused", "archived"},
                "paused": {"active", "archived"}, "archived": set()},
}


def _transition(kind: str, current: str, target: str) -> str:
    if target not in _TRANSITIONS[kind].get(current, set()):
        raise ValueError(f"illegal {kind} transition {current} -> {target}")
    return target


@dataclass
class Project:
    name: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    state: str = "draft"
    claims: list[str] = field(default_factory=list)

    def transition(self, target: str):
        self.state = _transition("project", self.state, target)
        return self


@dataclass
class ClaimWorkflow:
    claim_id: str
    project_id: str = ""
    state: str = "proposed"
    history: list[dict] = field(default_factory=list)

    def transition(self, target: str, actor: str = "system", note: str = ""):
        self.state = _transition("claim", self.state, target)
        self.history.append({"to": target, "actor": actor, "note": note,
                             "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        return self


@dataclass
class ExperimentJob:
    claim_id: str
    command: str
    priority: int = 5  # lower runs first
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    state: str = "queued"
    result: dict | None = None

    def transition(self, target: str):
        self.state = _transition("experiment", self.state, target)
        return self


class Scheduler:
    """Priority queue of experiment jobs with explicit state tracking."""

    def __init__(self):
        self._queue: list = []
        self._counter = itertools.count()
        self.jobs: dict[str, ExperimentJob] = {}

    def submit(self, job: ExperimentJob) -> ExperimentJob:
        self.jobs[job.id] = job
        heapq.heappush(self._queue, (job.priority, next(self._counter), job.id))
        return job

    def next_job(self) -> ExperimentJob | None:
        while self._queue:
            _prio, _n, job_id = heapq.heappop(self._queue)
            job = self.jobs[job_id]
            if job.state == "queued":
                return job.transition("scheduled")
        return None

    def cancel(self, job_id: str) -> ExperimentJob:
        return self.jobs[job_id].transition("cancelled")

    def pending(self) -> list[ExperimentJob]:
        return [j for j in self.jobs.values() if j.state in ("queued", "scheduled")]


class ControlPlane:
    """Orchestrates projects/claims/experiments/reviews via existing modules."""

    def __init__(self, reviewer=None, audit_log=None):
        self.projects: dict[str, Project] = {}
        self.claims: dict[str, ClaimWorkflow] = {}
        self.scheduler = Scheduler()
        self.reviewer = reviewer  # nirl.cross_lab_reviewer.CrossLabReviewer
        self.audit_log = audit_log

    def _audit(self, actor, action, detail):
        if self.audit_log:
            self.audit_log.append(actor, action, detail)

    def create_project(self, name: str, actor: str = "system") -> Project:
        project = Project(name=name)
        self.projects[project.id] = project
        self._audit(actor, "project.create", {"project_id": project.id, "name": name})
        return project

    def register_claim(self, claim_id: str, project_id: str = "",
                       actor: str = "system") -> ClaimWorkflow:
        if claim_id in self.claims:
            raise ValueError(f"claim already registered: {claim_id}")
        wf = ClaimWorkflow(claim_id=claim_id, project_id=project_id)
        self.claims[claim_id] = wf
        if project_id in self.projects:
            self.projects[project_id].claims.append(claim_id)
        self._audit(actor, "claim.register", {"claim_id": claim_id})
        return wf

    def schedule_experiment(self, claim_id: str, command: str, priority: int = 5,
                            actor: str = "system") -> ExperimentJob:
        if claim_id not in self.claims:
            raise ValueError(f"unknown claim: {claim_id}")
        job = self.scheduler.submit(ExperimentJob(claim_id, command, priority))
        self._audit(actor, "experiment.schedule",
                    {"job_id": job.id, "claim_id": claim_id})
        return job

    def run_next(self, runner, actor: str = "system") -> ExperimentJob | None:
        """runner(job) -> {'status': PASS|FAIL|INCONCLUSIVE|NOT_RUN, ...}.
        A runner exception becomes NOT_RUN, never a fabricated PASS."""
        job = self.scheduler.next_job()
        if job is None:
            return None
        job.transition("running")
        try:
            result = runner(job)
        except Exception as exc:
            result = {"status": "NOT_RUN", "reason": f"{type(exc).__name__}: {exc}"}
        job.result = result
        job.transition({"PASS": "passed", "FAIL": "failed",
                        "INCONCLUSIVE": "inconclusive"}.get(
                            result.get("status"), "not_run"))
        self._audit(actor, "experiment.finish",
                    {"job_id": job.id, "state": job.state})
        return job

    def submit_review(self, review, actor: str = "system") -> dict:
        if self.reviewer is None:
            raise RuntimeError("no reviewer configured on control plane")
        record = self.reviewer.submit(review)  # enforces E4/COI rules
        wf = self.claims.get(review.claim_id)
        if wf and wf.state == "under_review":
            wf.transition({"CONFIRMED": "confirmed", "REJECTED": "rejected"}.get(
                review.verdict, "inconclusive"), actor=actor,
                note=f"{review.layer.value} review by {review.reviewer_id}")
        self._audit(actor, "review.submit",
                    {"claim_id": review.claim_id, "verdict": review.verdict})
        return record

    def status(self) -> dict:
        return {"projects": len(self.projects), "claims": len(self.claims),
                "jobs": len(self.scheduler.jobs),
                "pending_jobs": len(self.scheduler.pending()),
                "claim_states": {s: sum(1 for c in self.claims.values() if c.state == s)
                                 for s in sorted(CLAIM_STATES)}}
