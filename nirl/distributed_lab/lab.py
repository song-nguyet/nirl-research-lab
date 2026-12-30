"""Distributed lab coordination primitives (local, deterministic).

This is the coordination layer only: workload assignment, experiment-ID
synchronisation and centralised evidence collection interfaces. It does not
itself move data between machines; transports plug in behind these interfaces.
Experiment IDs are content-derived (uuid5 over the manifest hash) so every
node derives the same ID for the same experiment without a central allocator.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field

_NAMESPACE = uuid.UUID("6f1d2c3a-0000-4000-8000-000000000031")  # NIRL v3.1 fixed ns


def experiment_id_for(manifest: dict) -> str:
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"),
                           default=str).encode()
    return str(uuid.uuid5(_NAMESPACE, hashlib.sha256(canonical).hexdigest()))


@dataclass
class Node:
    node_id: str
    cpu_cores: int
    ram_bytes: int
    labels: tuple = ()

    @property
    def capacity(self) -> float:
        return float(self.cpu_cores)


@dataclass
class WorkloadScheduler:
    """Deterministic greedy assignment: heaviest task to least-loaded node
    that satisfies the task's RAM requirement (ties broken by node_id)."""

    nodes: list

    def assign(self, tasks: list[dict]) -> dict:
        load = {n.node_id: 0.0 for n in self.nodes}
        assignments, unassigned = {}, []
        for task in sorted(tasks, key=lambda t: (-t.get("weight", 1.0), t["task_id"])):
            eligible = [n for n in self.nodes
                        if n.ram_bytes >= task.get("ram_bytes", 0)
                        and set(task.get("labels", ())) <= set(n.labels)]
            if not eligible:
                unassigned.append({"task_id": task["task_id"],
                                   "reason": "no node satisfies ram/labels"})
                continue
            node = min(eligible, key=lambda n: (load[n.node_id] / n.capacity,
                                                n.node_id))
            load[node.node_id] += task.get("weight", 1.0)
            assignments[task["task_id"]] = node.node_id
        return {"assignments": assignments, "unassigned": unassigned,
                "load": load}


@dataclass
class CentralEvidenceCollector:
    """Collects experiment records from nodes; dedupes by experiment_id and
    hash-chains submissions so tampering/reordering is detectable. The
    coordinator (not this class) appends to the signed evidence ledger."""

    _records: dict = field(default_factory=dict)
    _chain: list = field(default_factory=list)

    def submit(self, node_id: str, record: dict) -> dict:
        exp_id = record.get("experiment_id")
        if not exp_id:
            return {"accepted": False, "reason": "record has no experiment_id"}
        canonical = json.dumps(record, sort_keys=True, default=str).encode()
        record_hash = hashlib.sha256(canonical).hexdigest()
        existing = self._records.get(exp_id)
        if existing is not None:
            if existing["record_hash"] == record_hash:
                return {"accepted": True, "duplicate": True,
                        "experiment_id": exp_id}
            return {"accepted": False, "experiment_id": exp_id,
                    "reason": "conflicting record for same experiment_id"}
        prev = self._chain[-1]["entry_hash"] if self._chain else "0" * 64
        entry_hash = hashlib.sha256(
            f"{prev}:{node_id}:{record_hash}".encode()).hexdigest()
        self._records[exp_id] = {"node_id": node_id, "record": record,
                                 "record_hash": record_hash}
        self._chain.append({"experiment_id": exp_id, "node_id": node_id,
                            "prev_hash": prev, "entry_hash": entry_hash})
        return {"accepted": True, "duplicate": False, "experiment_id": exp_id,
                "entry_hash": entry_hash}

    def verify_chain(self) -> dict:
        prev = "0" * 64
        for entry in self._chain:
            expected = hashlib.sha256(
                f"{prev}:{entry['node_id']}:"
                f"{self._records[entry['experiment_id']]['record_hash']}"
                .encode()).hexdigest()
            if expected != entry["entry_hash"] or entry["prev_hash"] != prev:
                return {"valid": False, "at": entry["experiment_id"]}
            prev = entry["entry_hash"]
        return {"valid": True, "entries": len(self._chain), "head_hash": prev}

    def records(self) -> list[dict]:
        return [v["record"] for v in self._records.values()]
