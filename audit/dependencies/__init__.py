"""Dependency audit (V2): pin check, license presence, secret scan (E0)."""
from .checker import audit_dependencies

__all__ = ["audit_dependencies"]
