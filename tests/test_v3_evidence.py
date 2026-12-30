"""V3 evidence integrity: anchoring, key rotation/revocation, new statuses."""
import pytest

from core.evidence_engine import ed25519
from core.evidence_engine.anchoring import KeyRegistry, make_anchor, verify_anchor
from core.evidence_engine.ledger import Ledger

SEED = bytes(range(32))


def _ledger(tmp_path):
    led = Ledger(tmp_path / "ledger.jsonl", signing_seed=SEED)
    led.append({"claim_id": "X", "repository": "r", "status": "PASS",
                "evidence_level": "E1", "raw_result": {"ok": True}})
    return led


def test_anchor_roundtrip_and_tamper(tmp_path):
    led = _ledger(tmp_path)
    anchor = make_anchor(led, "https://example.invalid/release/v3",
                         "github-release", reviewer="lab")
    assert verify_anchor(anchor, led)["valid"]
    anchor["anchor_uri"] = "https://evil.invalid/"
    assert not verify_anchor(anchor, led)["valid"]


def test_key_rotation_and_revocation(tmp_path):
    reg = KeyRegistry(tmp_path / "keys.jsonl")
    pk1 = ed25519.keypair_from_seed(SEED)[1].hex()
    seed2 = bytes(range(32, 64))
    pk2 = ed25519.keypair_from_seed(seed2)[1].hex()
    reg.activate(pk1, signer_seed=SEED)
    assert reg.active_key() == pk1
    reg.rotate(pk2, old_seed=SEED)
    assert reg.active_key() == pk2
    reg.revoke(pk1, signer_seed=seed2, reason="rotated")
    assert reg.is_revoked(pk1) and not reg.is_revoked(pk2)
    assert reg.verify()["valid"]


def test_new_statuses_accepted_and_pass_still_guarded(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", signing_seed=SEED)
    led.append({"status": "NOT_RUN", "evidence_level": "E0",
                "raw_result": None, "limitations": "no docker"})
    led.append({"status": "INVALID_RUN", "evidence_level": "E0",
                "raw_result": None, "limitations": "timeout"})
    led.append({"status": "NOT_TESTABLE_YET", "evidence_level": "E0",
                "raw_result": None, "limitations": "no operational def"})
    with pytest.raises(ValueError):
        led.append({"status": "PASS", "evidence_level": "E1",
                    "raw_result": None})
    assert led.verify()["valid"]
