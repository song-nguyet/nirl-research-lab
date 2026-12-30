"""NIRL Omega4: Cosmic Knowledge Graph + hypothesis engine + discovery pipeline.

Entities: entity/concept/theory/equation/hypothesis/dataset/model/experiment/
observation/evidence/contradiction/uncertainty. Every relation carries
provenance. Competing theories coexist. Causation is never inferred from
correlation: a 'causes' edge requires an explicit research-design field.
AI may propose; only evidence + independent review can certify (enforced).
"""
from __future__ import annotations

NODE_TYPES = {"entity", "concept", "theory", "equation", "hypothesis", "dataset",
              "model", "experiment", "observation", "evidence", "contradiction",
              "uncertainty"}
EPISTEMIC = {"observation", "theory", "simulation", "prediction", "speculation"}


class KnowledgeGraph:
    def __init__(self):
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []

    def add_node(self, node_id: str, node_type: str, label: str,
                 epistemic: str, provenance: str) -> dict:
        if node_type not in NODE_TYPES:
            raise ValueError(f"bad node_type {node_type}")
        if epistemic not in EPISTEMIC:
            raise ValueError("epistemic label required: observation/theory/simulation/prediction/speculation")
        if not provenance:
            raise ValueError("provenance required for every node")
        node = {"id": node_id, "type": node_type, "label": label,
                "epistemic": epistemic, "provenance": provenance}
        self.nodes[node_id] = node
        return node

    def add_edge(self, src: str, dst: str, relation: str, provenance: str,
                 research_design: str | None = None) -> dict:
        if src not in self.nodes or dst not in self.nodes:
            raise KeyError("edge endpoints must exist")
        if not provenance:
            raise ValueError("provenance required for every relation")
        if relation == "causes" and not research_design:
            raise ValueError("causation requires an explicit research design; "
                             "correlation alone is refused")
        edge = {"src": src, "dst": dst, "relation": relation,
                "provenance": provenance, "research_design": research_design}
        self.edges.append(edge)
        return edge

    def competing_theories(self, concept_id: str) -> list[dict]:
        ids = [e["src"] for e in self.edges
               if e["dst"] == concept_id and e["relation"] == "explains"]
        return [self.nodes[i] for i in ids if self.nodes[i]["type"] == "theory"]

    def contradictions(self) -> list[dict]:
        return [e for e in self.edges if e["relation"] == "contradicts"]

    def summary(self) -> dict:
        return {"nodes": len(self.nodes), "edges": len(self.edges),
                "by_type": {t: sum(1 for n in self.nodes.values() if n["type"] == t)
                            for t in sorted(NODE_TYPES)},
                "by_epistemic": {t: sum(1 for n in self.nodes.values() if n["epistemic"] == t)
                                 for t in sorted(EPISTEMIC)}}


PIPELINE_STEPS = ["research_question", "literature_dataset_retrieval",
                  "competing_hypotheses", "mathematical_modeling",
                  "simulation_experiment_design", "baseline_comparison",
                  "statistical_evaluation", "falsification_adversarial_review",
                  "independent_reproduction", "transparent_publication"]


class HypothesisEngine:
    """Discovery pipeline state machine. AI-proposed hypotheses are labelled
    speculation until evidence; certification requires E>=2 evidence AND an
    unaffiliated reviewer - the proposer can never certify (enforced)."""

    def __init__(self):
        self.hypotheses: dict[str, dict] = {}

    def propose(self, hid: str, statement: str, falsification_condition: str,
                proposer: str, proposer_is_ai: bool = False) -> dict:
        if not falsification_condition:
            raise ValueError("every claim must have a falsification condition")
        h = {"id": hid, "statement": statement,
             "falsification_condition": falsification_condition,
             "proposer": proposer, "proposer_is_ai": proposer_is_ai,
             "epistemic": "speculation", "step_index": 0,
             "step": PIPELINE_STEPS[0], "evidence": [], "certified": False}
        self.hypotheses[hid] = h
        return h

    def advance(self, hid: str, evidence_record: dict | None = None) -> dict:
        h = self.hypotheses[hid]
        if evidence_record:
            h["evidence"].append(evidence_record)
            if evidence_record.get("evidence_level") in ("E2", "E3", "E4"):
                h["epistemic"] = "prediction"
        if h["step_index"] < len(PIPELINE_STEPS) - 1:
            h["step_index"] += 1
            h["step"] = PIPELINE_STEPS[h["step_index"]]
        return h

    def certify(self, hid: str, reviewer: str, reviewer_affiliated: bool) -> dict:
        h = self.hypotheses[hid]
        if reviewer == h["proposer"]:
            raise ValueError("proposer cannot certify own conclusion (AI or human)")
        if reviewer_affiliated:
            raise ValueError("E4-grade certification requires unaffiliated reviewer")
        if not any(e.get("evidence_level") in ("E2", "E3", "E4") for e in h["evidence"]):
            raise ValueError("certification requires E2+ evidence")
        h["certified"] = True
        h["certified_by"] = reviewer
        return h
