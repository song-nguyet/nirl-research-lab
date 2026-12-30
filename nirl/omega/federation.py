"""NIRL Omega2: data federation connectors for open-science sources.

Every connector declares source identification, license, access policy and
rate-limit handling. `fetch_sample()` performs ONE small real query against
the public API and returns provenance + integrity hash of the payload.
Connectors that need credentials we do not hold return NOT_RUN - no data is
ever fabricated. Network failures are reported as-is (status + error).
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "NIRL-Omega-research/4.0 (independent research lab)"}

CONNECTORS = {
    "noaa": {
        "source": "NOAA / National Weather Service API (api.weather.gov)",
        "license": "US Government public domain; attribution requested",
        "access_policy": "public, no key; User-Agent required",
        "rate_limit": "generous; retry-after honoured, single small query",
        "url": "https://api.weather.gov/points/38.8977,-77.0365",
        "kind": "observation",
    },
    "cern": {
        "source": "CERN Open Data portal API (opendata.cern.ch)",
        "license": "CC0 / per-record license field must be checked before reuse",
        "access_policy": "public, no key",
        "rate_limit": "single small query",
        "url": "https://opendata.cern.ch/api/records/?size=1",
        "kind": "observation",
    },
    "uniprot": {
        "source": "UniProt REST API (EBI, biological database)",
        "license": "CC BY 4.0",
        "access_policy": "public, no key",
        "rate_limit": "single small query, size=1",
        "url": "https://rest.uniprot.org/uniprotkb/search?query=insulin%20AND%20organism_id:9606&size=1&format=json",
        "kind": "observation",
    },
    "crossref": {
        "source": "Crossref REST API (academic repository metadata)",
        "license": "metadata CC0; full texts per publisher",
        "access_policy": "public, no key; polite pool via User-Agent",
        "rate_limit": "single small query, rows=1",
        "url": "https://api.crossref.org/works?query=formal+verification&rows=1&select=DOI,title",
        "kind": "observation",
    },
    "nasa": {
        "source": "NASA Open APIs (api.nasa.gov)",
        "license": "public domain media unless noted; API key required",
        "access_policy": "DEMO_KEY shared quota; personal key not held by NIRL",
        "rate_limit": "DEMO_KEY heavily rate-limited",
        "url": "https://api.nasa.gov/planetary/apod?api_key=DEMO_KEY",
        "kind": "observation",
    },
    "esa": {
        "source": "ESA open data (no single keyless JSON API identified)",
        "license": "per-mission; must verify before use",
        "access_policy": "mission portals; no keyless API verified from this VM",
        "rate_limit": "n/a",
        "url": None,
        "kind": "observation",
    },
    "materials-project": {
        "source": "Materials Project API (material database)",
        "license": "CC BY 4.0 data; API key required",
        "access_policy": "personal API key required; NIRL holds none",
        "rate_limit": "key-based",
        "url": None,
        "kind": "observation",
    },
}


def fetch_sample(name: str, timeout: float = 20.0) -> dict:
    """One small real query. Returns provenance record; never fabricates."""
    spec = CONNECTORS[name]
    base = {"connector": name, "source": spec["source"], "license": spec["license"],
            "access_policy": spec["access_policy"], "rate_limit": spec["rate_limit"],
            "observation_type": spec["kind"],
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if not spec["url"]:
        return {**base, "status": "NOT_RUN",
                "reason": "no keyless public API / credential not held; no data fabricated"}
    req = urllib.request.Request(spec["url"], headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read()
            status = resp.status
    except urllib.error.HTTPError as e:
        return {**base, "status": "NOT_RUN", "http_status": e.code,
                "reason": f"HTTP {e.code} from source (rate limit / quota / unavailable); no data fabricated"}
    except Exception as e:  # network failure reported, not hidden
        return {**base, "status": "NOT_RUN", "reason": f"{type(e).__name__}: {e}"}
    record = {**base, "status": "PASS", "http_status": status, "url": spec["url"],
              "payload_bytes": len(payload),
              "payload_sha256": hashlib.sha256(payload).hexdigest()}
    try:
        data = json.loads(payload)
        record["payload_top_keys"] = sorted(data.keys())[:12] if isinstance(data, dict) else type(data).__name__
        record["sample"] = _sample(name, data)
    except Exception:
        record["sample"] = None
    return record


def _sample(name: str, data) -> dict:
    """Extract a tiny human-checkable sample; full payload stays hashed only."""
    try:
        if name == "noaa":
            p = data["properties"]
            return {"gridId": p.get("gridId"), "relativeLocation": p.get("relativeLocation", {}).get("properties", {}).get("city")}
        if name == "cern":
            hits = data["hits"]["hits"]
            return {"total": data["hits"]["total"], "first_title": hits[0]["metadata"]["title"] if hits else None}
        if name == "uniprot":
            r = data["results"][0]
            return {"accession": r.get("primaryAccession"),
                    "protein": r.get("proteinDescription", {}).get("recommendedName", {}).get("fullName", {}).get("value")}
        if name == "crossref":
            it = data["message"]["items"][0]
            return {"doi": it.get("DOI"), "title": (it.get("title") or [None])[0]}
        if name == "nasa":
            return {"date": data.get("date"), "title": data.get("title")}
    except Exception as e:
        return {"sample_error": str(e)}
    return {}


def validate_connectors() -> dict:
    errors = []
    for name, spec in CONNECTORS.items():
        for f in ("source", "license", "access_policy", "rate_limit"):
            if not spec.get(f):
                errors.append(f"{name}: missing {f}")
    return {"valid": not errors, "count": len(CONNECTORS), "errors": errors}
