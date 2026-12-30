"""Source-code audit (V2 name). Wrapper/alias over audit.code_audit."""
from audit.code_audit.checker import code_audit
from core.source_analyzer.analyzer import analyze, python_dead_code, scan_secrets

__all__ = ["code_audit", "analyze", "python_dead_code", "scan_secrets"]
