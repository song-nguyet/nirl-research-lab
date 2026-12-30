"""NIRL Omega: cosmic-scale universal research infrastructure (v4.0.0-omega).

Expansion of NIRL v3.1. Evidence before claims; simulations labelled
simulation; absent hardware/credentials = NOT_RUN, never fabricated.
"""
from .institutes import INSTITUTES, get_institute, validate_institutes
from .knowledge_graph import HypothesisEngine, KnowledgeGraph
from .systems import (UniversalResearchRegistry, compute_adapters,
                      governance_check, validate_evidence_metadata)

__all__ = ["INSTITUTES", "get_institute", "validate_institutes",
           "HypothesisEngine", "KnowledgeGraph", "UniversalResearchRegistry",
           "compute_adapters", "governance_check", "validate_evidence_metadata"]
__version__ = "4.0.0-omega"
