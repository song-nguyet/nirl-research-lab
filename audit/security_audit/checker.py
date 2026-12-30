"""Security auditor: static checks over source for the spec 5.5 surface.
Findings are signals for manual review, labelled E0, never proof of exploitability."""
import re
from pathlib import Path
from core.source_analyzer.analyzer import scan_secrets

CHECKS = {
 "nonce_from_counter_only": re.compile(r"nonce\s*=\s*(counter|seq|0+)\b"),
 "empty_nonce_default": re.compile(r"nonce\s*=\s*b?['\"]{2}"),
 "psk_optional": re.compile(r"psk.*(or\s+b?['\"]{2}|None|optional)", re.I),
 "md5_or_sha1": re.compile(r"hashlib\.(md5|sha1)\b"),
 "random_module_crypto": re.compile(r"random\.(random|randint|getrandbits)"),
 "eval_exec": re.compile(r"\b(eval|exec)\s*\("),
 "shell_true": re.compile(r"shell\s*=\s*True"),
 "verify_false": re.compile(r"verify\s*=\s*False"),
 "pickle_load": re.compile(r"pickle\.loads?\b"),
 "constant_time_compare_missing": re.compile(r"(mac|tag|hmac|digest)\s*==\s*"),
}
SURFACE = ["authentication","authorization","encryption","key management","replay",
 "mitm","nonce reuse","side-channel","data leakage","supply-chain","sandbox escape",
 "dependency vulnerabilities"]

def audit_source(root):
    findings = []
    for p in sorted(Path(root).rglob("*.py")):
        if ".git" in p.parts:
            continue
        text = p.read_text(errors="ignore")
        for i, line in enumerate(text.splitlines(), 1):
            for kind, pat in CHECKS.items():
                if pat.search(line):
                    findings.append({"file": str(p.relative_to(root)), "line": i, "kind": kind,
                                     "evidence_level": "E0"})
    return {"root": str(root), "surface": SURFACE,
            "secret_findings": scan_secrets(root), "pattern_findings": findings}
