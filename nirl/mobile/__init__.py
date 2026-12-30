"""Mobile integration interface (NIRL v3.1) for the Android client
(org.nirl.client, v3.0 APK). This is the server-side contract the client
consumes; it does not claim a physical-device test — none has run yet.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from nirl.api import GROUPS

ANDROID_PACKAGE = "org.nirl.client"
CLIENT_ENDPOINTS = [f"/api/v1/{g}" for g in GROUPS] + ["/healthz"]


@dataclass
class MobileClientConfig:
    base_url: str = "http://127.0.0.1:8000"
    package: str = ANDROID_PACKAGE
    auth: str = "bearer-token (entered on device, stored in Android Keystore)"
    endpoints: list[str] = field(default_factory=lambda: list(CLIENT_ENDPOINTS))
    offline_queue: str = ("review/reproduction submissions queue locally and "
                          "sync on reconnect; evidence reads are cacheable, "
                          "writes are never auto-retried without user action")
    physical_device_tested: bool = False  # honest status, v3.0 + v3.1


def client_manifest() -> dict:
    cfg = MobileClientConfig()
    return {"package": cfg.package, "auth": cfg.auth,
            "endpoints": cfg.endpoints, "offline_queue": cfg.offline_queue,
            "physical_device_tested": cfg.physical_device_tested,
            "install_doc": "docs/INSTALL-ANDROID.md (v3.0)"}
