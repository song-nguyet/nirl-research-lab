"""Code + architecture audit wrappers over the source analyzer."""
from core.source_analyzer.analyzer import analyze
from pathlib import Path

def code_audit(root):
    return analyze(root)

def architecture_audit(root):
    root = Path(root)
    top = sorted(p.name for p in root.iterdir() if not p.name.startswith(".git"))
    py_files = list(root.rglob("*.py"))
    loc = 0
    for p in py_files:
        try:
            loc += len(p.read_text(errors="ignore").splitlines())
        except OSError:
            pass
    return {"root": str(root), "top_level": top, "python_files": len(py_files),
            "python_loc": loc, "has_dockerfile": (root/"Dockerfile").exists(),
            "has_ci": (root/".github/workflows").exists()}
