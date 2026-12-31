import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pytest
from hypothesis import given, strategies as st

from core.evidence_engine import ed25519
from core.evidence_engine.ledger import Ledger
from core.benchmark_engine.engine import mean_ci, classification_metrics, run_benchmark
from core.experiment_runner.runner import run_experiment, compare_results
from core.repository_scanner.scanner import local_manifest
from core.source_analyzer.analyzer import scan_secrets
from audit.mathematical_audit.checker import gram_preservation, check_identity
from audit.scientific_audit.claims import Claim, ClaimRegistry
from benchmarks.holoneuralese.hrr_suite import capacity_sweep, test_surgical_redaction as redaction_probe, test_stego_spread_spectrum as stego_probe
from benchmarks.neuralese_sdk.crypto_suite import test_rfc7748 as rfc7748, test_rfc8439 as rfc8439, test_rfc5869 as rfc5869, test_mitm_unauthenticated_handshake as mitm_probe, fuzz_parser, aead_encrypt, aead_decrypt
from benchmarks.universal_cognitive_bus.ucb_suite import gram_dictionary_attack, adaptive_attacker

# RFC 8032 test vector 1 (empty message)
def test_ed25519_rfc8032():
    sk = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    pk = bytes.fromhex("d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
    sig = bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
                        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
    assert ed25519.keypair_from_seed(sk)[1] == pk
    assert ed25519.sign(sk, b"") == sig
    assert ed25519.verify(pk, b"", sig)
    assert not ed25519.verify(pk, b"x", sig)

def test_ledger_chain_and_tamper(tmp_path):
    led = Ledger(tmp_path/"l.jsonl", signing_seed=os.urandom(32))
    led.append({"claim_id":"C1","repository":"r","evidence_level":"E1","status":"PASS",
                "raw_result":{"x":1},"command":"t","random_seed":0})
    led.append({"claim_id":"C2","repository":"r","evidence_level":"E0","status":"FAIL",
                "raw_result":{"x":0},"command":"t","random_seed":0})
    assert led.verify()["valid"]
    lines = (tmp_path/"l.jsonl").read_text().splitlines()
    rec = json.loads(lines[0]); rec["status"] = "FAIL"
    (tmp_path/"l.jsonl").write_text(json.dumps(rec)+"\n"+lines[1]+"\n")
    assert not led.verify()["valid"]

def test_ledger_pass_requires_result(tmp_path):
    led = Ledger(tmp_path/"l.jsonl")
    with pytest.raises(ValueError):
        led.append({"claim_id":"C","repository":"r","evidence_level":"E1","status":"PASS"})

@given(st.lists(st.floats(-100,100,allow_nan=False), min_size=2, max_size=20))
def test_mean_ci_contains_mean(vals):
    r = mean_ci(vals)
    assert r["ci95"][0] <= r["mean"] <= r["ci95"][1]

def test_metrics_and_benchmark():
    m = classification_metrics([0,1,1,0],[0,1,0,0])
    assert m["accuracy"] == 0.75
    b = run_benchmark(lambda s: {"v": float(s)}, seeds=[1,2,3])
    assert b["metrics"]["v"]["mean"] == 2.0

def test_experiment_runner_and_compare():
    log = run_experiment([sys.executable,"-c","print('hi')"], seed=7)
    assert log["returncode"] == 0 and "hi" in log["stdout_tail"]
    assert compare_results({"a":1.0},{"a":1.0})["match"]
    assert not compare_results({"a":1.0},{"a":2.0})["match"]

def test_manifest_and_secrets(tmp_path):
    (tmp_path/"a.py").write_text("api_key = 'sk-1234567890abcdef'\n")
    man = local_manifest(tmp_path)
    assert man["entries"][0]["sha256"]
    assert scan_secrets(tmp_path)

def test_math_auditor():
    assert gram_preservation()["pass"]
    assert check_identity(lambda x: (x*x, x**2), [1,2,3])["pass"]

def test_claim_registry(tmp_path):
    reg = ClaimRegistry(tmp_path/"claims.json")
    reg.add(Claim(claim_id="X-1", description="d", repository="holoneuralese"))
    reg.save()
    assert ClaimRegistry(tmp_path/"claims.json").by_repo("holoneuralese")

def test_hrr_capacity_and_redaction():
    cap = capacity_sweep(ks=(8,48), trials=10)
    assert cap["top1_by_k"]["8"] >= 0.95
    assert cap["top1_by_k"]["48"] < cap["top1_by_k"]["8"]
    red = redaction_probe()
    assert red["kept_branch_cosine"] > red["removed_branch_cosine"]
    assert stego_probe()["bit_recovery_rate"] > 0.9

def test_crypto_rfc_vectors():
    assert rfc7748()["alice_pub_ok"] and rfc7748()["dh_symmetry_ok"]
    assert rfc7748()["vector1"] == "c3da55379de9c6908e94ea4df28d084f32eccf03491c71f754b4075577a28552"
    r = rfc8439(); assert r["tag_ok"] and r["roundtrip_ok"]
    assert rfc5869()["okm_ok"]

def test_mitm_and_fuzz():
    m = mitm_probe()
    assert m["mitm_succeeds_without_auth"] and m["psk_transcript_mac_blocks_mitm"]
    def parse(blob):
        if len(blob) < 4: raise ValueError("short")
        return blob[:2] == b"NT"
    f = fuzz_parser(parse, cases=200)
    assert f["cases"] == 200

@given(st.binary(min_size=0, max_size=64))
def test_aead_roundtrip(pt):
    key, nonce = os.urandom(32), os.urandom(12)
    ct, tag = aead_encrypt(key, nonce, pt, b"aad")
    assert aead_decrypt(key, nonce, ct, tag, b"aad") == pt

def test_ucb_attacks():
    assert gram_dictionary_attack(n_query=32)["identification_rate"] > 0.9
    assert adaptive_attacker()["full_vocab_identification"] > 0.9

def test_dashboard_api():
    from fastapi.testclient import TestClient
    from dashboard.app import app
    c = TestClient(app)
    assert c.get("/api/summary").status_code == 200
    assert "NIRL" in c.get("/").text

def test_phase2_suites_importable():
    from benchmarks.jepa_neuralese.jepa_suite import run_all as j
    from benchmarks.jko_neuralese.jko_suite import run_all as k
    from benchmarks.stego_firewall.stego_suite import run_all as s
    assert callable(j) and callable(k) and callable(s)

def test_phase2_claims_registered():
    claims = json.loads((Path(__file__).parent.parent/"evidence/claims.json").read_text())
    ids = {c["claim_id"] for c in claims}
    assert {"JEPA-SJ1-SJ3","JKO-BRIDGE-TOP1","STEGO-SSPJ-CORE"} <= ids
    assert all(c["verdict"] in ("CONFIRMED","REJECTED","INCONCLUSIVE","NOT_RUN") for c in claims)
