"""Repository scanner: GitHub metadata, commit SHA, tree inventory, SHA-256 manifests.
Original repositories are treated read-only; this module only issues GET requests."""
import hashlib, json, urllib.request, urllib.error
from pathlib import Path

API = "https://api.github.com"
TARGET_REPOS = ["holoneuralese","neuralese-sdk","jko-neuralese","neuralese-stego-sspj",
 "neuralese-pocket-lab","sheaf-neuralese","koopman-neuralese","axiom-latentshark",
 "universal-cognitive-bus","quantum-fisher-neuralese","yang-mills-rg-neuralese",
 "ads-cft-neuralese","category-topos-neuralese","jepa-neuralese",
 "song-nguyet.github.io","song-nguyet"]

def _get(url, token=None):
    req = urllib.request.Request(url, headers={"Accept":"application/vnd.github+json",
        "User-Agent":"nirl-research-lab"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:  # nosec B310 - URL built only for api.github.com
        return json.load(r)

def scan_repo(owner, name, token=None):
    meta = _get(f"{API}/repos/{owner}/{name}", token)
    branch = meta["default_branch"]
    commit = _get(f"{API}/repos/{owner}/{name}/commits/{branch}", token)
    tree = _get(f"{API}/repos/{owner}/{name}/git/trees/{commit['sha']}?recursive=1", token)
    files = [t for t in tree.get("tree", []) if t["type"] == "blob"]
    manifest_entries = [{"path": t["path"], "size": t.get("size", 0), "git_blob_sha": t["sha"]}
                        for t in sorted(files, key=lambda x: x["path"])]
    manifest_hash = hashlib.sha256(json.dumps(
        {"repo": f"{owner}/{name}", "commit": commit["sha"], "files": manifest_entries},
        sort_keys=True).encode()).hexdigest()
    exts = {}
    for t in files:
        ext = Path(t["path"]).suffix.lower() or "(none)"
        exts[ext] = exts.get(ext, 0) + 1
    return {"repository": f"{owner}/{name}", "description": meta.get("description"),
        "default_branch": branch, "commit_sha": commit["sha"],
        "commit_date": commit["commit"]["committer"]["date"],
        "license": (meta.get("license") or {}).get("spdx_id"),
        "stars": meta["stargazers_count"], "size_kb": meta["size"],
        "file_count": len(files), "extensions": exts,
        "has_readme": any(t["path"].lower() == "readme.md" for t in files),
        "has_tests": any("test" in t["path"].lower() for t in files),
        "has_ci": any(t["path"].startswith(".github/workflows/") for t in files),
        "manifest": {"entries": manifest_entries, "manifest_sha256": manifest_hash}}

def scan_all(owner="song-nguyet", repos=None, token=None):
    results, errors = [], {}
    for name in (repos or TARGET_REPOS):
        try:
            results.append(scan_repo(owner, name, token))
        except Exception as e:  # recorded, never silently dropped
            errors[name] = f"{type(e).__name__}: {e}"
    return {"owner": owner, "scanned": results, "errors": errors}

def local_manifest(root):
    """SHA-256 manifest of a local directory (content hashes, not git blob hashes)."""
    root = Path(root); entries = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.parts:
            data = p.read_bytes()
            entries.append({"path": str(p.relative_to(root)), "size": len(data),
                            "sha256": hashlib.sha256(data).hexdigest()})
    return {"root": str(root), "entries": entries,
            "manifest_sha256": hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()}
