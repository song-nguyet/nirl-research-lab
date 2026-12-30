"""Adapters for original-repository snapshots (NIRL v3, fail-closed)."""
from core.adapters.base import OriginalCodeAdapter
from core.adapters.ntp import NTPAdapter
from core.adapters.ucb import UCBAdapter

__all__ = ["OriginalCodeAdapter", "NTPAdapter", "UCBAdapter"]
