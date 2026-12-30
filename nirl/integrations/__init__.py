"""Integrations (NIRL v3.1): PC / Android integration contract + registry
interface for external systems (anchor backends, CVE lookup, CI). External
integrations are interfaces with honest status, not faked connections.
"""
from __future__ import annotations

PC_INTEGRATION = """# NIRL v3.1 PC integration
- Backend v3.0 unchanged: `python nirl.py api` (FastAPI, /api/v1, 20 endpoints).
- v3.1 section-17 router: `from nirl.api import create_app; create_app()`
  or mount `create_router()` in a fresh app / under a prefix (route names
  overlap v3.0 groups by design of the spec).
- Auth: set NIRL_API_TOKEN; writes fail closed (403) when unset.
- Dashboard v3.0 (17 views) unchanged; v3.1 portal views via
  nirl.dashboard.DashboardExtension.
- Install: docs/INSTALL-PC.md (v3.0) still applies; no new dependencies.
"""

ANDROID_INTEGRATION = """# NIRL v3.1 Android integration
- Client package: org.nirl.client (v3.0 APK, docs/INSTALL-ANDROID.md).
- Contract: nirl.mobile.client_manifest() — bearer token in Android
  Keystore, endpoints /api/v1/{targets,claims,experiments,benchmarks,
  models,datasets,hardware,evidence,reviews,reproductions,reports}.
- Offline: submissions queue on device, sync on reconnect, no silent retry.
- Status: NOT tested on a physical device (v3.0 and v3.1). Do not claim
  otherwise until a device run is recorded in the ledger.
"""

INTEGRATION_STATUS = [
    {"name": "pc-backend-v30", "status": "operational", "detail": "20 endpoints"},
    {"name": "api-v31-router", "status": "implemented", "detail": "section-17 groups"},
    {"name": "android-client", "status": "built-not-device-tested",
     "detail": "org.nirl.client"},
    {"name": "external-anchor", "status": "interface-only",
     "detail": "LocalFileAnchor is NOT external; GitHub-release anchor from v3.0"},
    {"name": "cve-lookup", "status": "interface-only",
     "detail": "DependencyScanner.cve_lookup pluggable; offline checks run"},
    {"name": "cloud", "status": "not-deployed", "detail": "no cloud deployment in v3.1"},
]


class IntegrationRegistry:
    def __init__(self):
        self._items = {i["name"]: dict(i) for i in INTEGRATION_STATUS}

    def register(self, name: str, status: str, detail: str = ""):
        self._items[name] = {"name": name, "status": status, "detail": detail}

    def status(self) -> list[dict]:
        return list(self._items.values())
