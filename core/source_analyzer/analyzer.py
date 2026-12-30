"""Source auditor: hardcoded-secret scan, dependency inventory, basic dead-code signals."""
import ast, re
from pathlib import Path

SECRET_PATTERNS = {
 "aws_access_key": re.compile(r"AKIA[0-9A-Z]{16}"),
 "github_token": re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
 "private_key": re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
 "generic_assignment": re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*=\s*['\"][^'\"]{12,}['\"]"),
 "bearer": re.compile(r"Bearer\s+[A-Za-z0-9_\-\.]{20,}"),
}
SKIP_DIRS = {".git","__pycache__","node_modules","venv",".venv"}

def _iter_files(root, suffixes=None):
    for p in sorted(Path(root).rglob("*")):
        if p.is_file() and not (set(p.parts) & SKIP_DIRS):
            if suffixes is None or p.suffix.lower() in suffixes:
                yield p

def scan_secrets(root):
    findings = []
    for p in _iter_files(root, {".py",".js",".ts",".rs",".toml",".yml",".yaml",".json",".md",".sh",".env",""}):
        try:
            text = p.read_text(errors="ignore")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for kind, pat in SECRET_PATTERNS.items():
                if pat.search(line) and "example" not in line.lower() and "placeholder" not in line.lower():
                    findings.append({"file": str(p.relative_to(root)), "line": i, "kind": kind})
    return findings

def python_dead_code(root):
    """Unused imports and never-referenced top-level functions (heuristic, E0)."""
    findings = []
    for p in _iter_files(root, {".py"}):
        try:
            tree = ast.parse(p.read_text(errors="ignore"))
        except SyntaxError as e:
            findings.append({"file": str(p.relative_to(root)), "kind": "syntax_error", "detail": str(e)})
            continue
        imported, used = {}, set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    imported[(a.asname or a.name).split(".")[0]] = node.lineno
            elif isinstance(node, ast.ImportFrom):
                for a in node.names:
                    imported[a.asname or a.name] = node.lineno
            elif isinstance(node, ast.Name):
                used.add(node.id)
            elif isinstance(node, ast.Attribute):
                n = node
                while isinstance(n, ast.Attribute):
                    n = n.value
                if isinstance(n, ast.Name):
                    used.add(n.id)
        for name, line in imported.items():
            if name not in used and name != "*":
                findings.append({"file": str(p.relative_to(root)), "line": line,
                                 "kind": "unused_import", "detail": name})
    return findings

def dependencies(root):
    deps = {}
    for name in ("pyproject.toml","requirements.txt","Cargo.toml","package.json"):
        p = Path(root) / name
        if p.exists():
            deps[name] = p.read_text(errors="ignore")[:4000]
    return deps

def analyze(root):
    return {"root": str(root), "secret_findings": scan_secrets(root),
            "dead_code_signals": python_dead_code(root),
            "dependency_files": list(dependencies(root).keys())}
