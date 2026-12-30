"""Adapter for the original universal-cognitive-bus snapshot (UCB code).

Inherits the full fail-closed contract from OriginalCodeAdapter; only the
repository identity and default in-sandbox command are specific here. The
default argv runs the snapshot's own test suite inside the container and is
overridable per run; on a host without Docker it returns NOT_RUN.
"""
from core.adapters.base import OriginalCodeAdapter


class UCBAdapter(OriginalCodeAdapter):
    repository = "universal-cognitive-bus"
    default_argv = ["python3", "-m", "pytest", "-q"]
