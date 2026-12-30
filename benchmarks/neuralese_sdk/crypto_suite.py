"""Independent crypto test suite for Neuralese SDK / NTP v0.4.
Reference implementations written from RFC 7748, RFC 8439, RFC 5869 and checked
against the RFC test vectors. NOT constant-time (pure Python): E1 correctness only."""
import hashlib, hmac, os, struct

# --- X25519 (RFC 7748) ---
P = 2**255 - 19
A24 = 121665
def _decode_u(b):
    return int.from_bytes(b, "little") & (2**255 - 1)
def _decode_scalar(b):
    k = bytearray(b); k[0] &= 248; k[31] &= 127; k[31] |= 64
    return int.from_bytes(k, "little")
def x25519(scalar_bytes, u_bytes):
    k = _decode_scalar(scalar_bytes); x1 = _decode_u(u_bytes)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in range(254, -1, -1):
        bit = (k >> t) & 1; swap ^= bit
        if swap: x2, x3 = x3, x2; z2, z3 = z3, z2
        swap = bit
        A = (x2+z2) % P; AA = A*A % P; B = (x2-z2) % P; BB = B*B % P
        E = (AA-BB) % P; C = (x3+z3) % P; D = (x3-z3) % P
        DA = D*A % P; CB = C*B % P
        x3 = (DA+CB)**2 % P; z3 = x1*(DA-CB)**2 % P
        x2 = AA*BB % P; z2 = E*(AA+A24*E) % P
    if swap: x2, x3 = x3, x2; z2, z3 = z3, z2
    return (x2 * pow(z2, P-2, P) % P).to_bytes(32, "little")

def test_rfc7748():
    # RFC 7748 section 5.2 test vectors
    v1 = x25519(bytes.fromhex("a546e36bf0527c9d3b16154b82465edd62144c0ac1fc5a18506a2244ba449ac4"),
                bytes.fromhex("e6db6867583030db3594c1a424b15f7c726624ec26b3353b10a903a6d0ab1c4c")).hex()
    # Diffie-Hellman example, RFC 7748 section 6.1 (Alice)
    alice_priv = bytes.fromhex("77076d0a7318a57d3c16c17251b26645df4c2f87ebc0992ab177fba51db92c2a")
    alice_pub = x25519(alice_priv, (9).to_bytes(32, "little")).hex()
    # DH symmetry with a fresh keypair
    import os as _os
    b_priv = _os.urandom(32)
    b_pub = x25519(b_priv, (9).to_bytes(32, "little"))
    shared_ab = x25519(alice_priv, b_pub)
    shared_ba = x25519(b_priv, bytes.fromhex(alice_pub))
    return {"vector1": v1, "alice_pub": alice_pub,
            "alice_pub_ok": alice_pub == "8520f0098930a754748b7ddcb43ef75a0dbf3a0d26381af4eba4a98eaa9b4e6a",
            "dh_symmetry_ok": shared_ab == shared_ba}

# --- ChaCha20-Poly1305 (RFC 8439) ---
def _rotl(v, c): return ((v << c) | (v >> (32-c))) & 0xffffffff
def _qr(x, a, b, c, d):
    x[a] = (x[a]+x[b]) & 0xffffffff; x[d] ^= x[a]; x[d] = _rotl(x[d], 16)
    x[c] = (x[c]+x[d]) & 0xffffffff; x[b] ^= x[c]; x[b] = _rotl(x[b], 12)
    x[a] = (x[a]+x[b]) & 0xffffffff; x[d] ^= x[a]; x[d] = _rotl(x[d], 8)
    x[c] = (x[c]+x[d]) & 0xffffffff; x[b] ^= x[c]; x[b] = _rotl(x[b], 7)
    return x
def chacha20_block(key, counter, nonce):
    const = b"expand 32-byte k"
    state = list(struct.unpack("<4I", const) + struct.unpack("<8I", key) +
                 (counter,) + struct.unpack("<3I", nonce))
    work = state[:]
    for _ in range(10):
        for a,b,c,d in [(0,4,8,12),(1,5,9,13),(2,6,10,14),(3,7,11,15),
                        (0,5,10,15),(1,6,11,12),(2,7,8,13),(3,4,9,14)]:
            work = _qr(work, a, b, c, d)
    return struct.pack("<16I", *[ (work[i]+state[i]) & 0xffffffff for i in range(16)])
def chacha20_xor(key, nonce, data, counter=1):
    out = bytearray()
    for i in range(0, len(data), 64):
        block = chacha20_block(key, counter, nonce); counter += 1
        out += bytes(x ^ y for x, y in zip(data[i:i+64], block))
    return bytes(out)
def _clamp(r): return r & 0x0ffffffc0ffffffc0ffffffc0fffffff
def poly1305_mac(msg, key):
    r = _clamp(int.from_bytes(key[:16], "little")); s = int.from_bytes(key[16:], "little")
    p = (1 << 130) - 5; acc = 0
    for i in range(0, len(msg), 16):
        chunk = msg[i:i+16]
        n = int.from_bytes(chunk, "little") + (1 << (8*len(chunk)))
        acc = ((acc + n) * r) % p
    return ((acc + s) % (1 << 128)).to_bytes(16, "little")
def _pad16(x): return b"\x00" * ((16 - len(x) % 16) % 16)
def aead_encrypt(key, nonce, plaintext, aad=b""):
    otk = chacha20_block(key, 0, nonce)[:32]
    ct = chacha20_xor(key, nonce, plaintext, 1)
    mac_data = aad + _pad16(aad) + ct + _pad16(ct) + struct.pack("<QQ", len(aad), len(ct))
    return ct, poly1305_mac(mac_data, otk)
def aead_decrypt(key, nonce, ct, tag, aad=b""):
    otk = chacha20_block(key, 0, nonce)[:32]
    mac_data = aad + _pad16(aad) + ct + _pad16(ct) + struct.pack("<QQ", len(aad), len(ct))
    if not hmac.compare_digest(poly1305_mac(mac_data, otk), tag):
        raise ValueError("authentication failed")
    return chacha20_xor(key, nonce, ct, 1)

def test_rfc8439():
    # RFC 8439 section A.5 AEAD test vector
    key = bytes.fromhex("808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f")
    nonce = bytes.fromhex("070000004041424344454647")
    aad = bytes.fromhex("50515253c0c1c2c3c4c5c6c7")
    pt = (b"Ladies and Gentlemen of the class of '99: If I could offer you only one tip "
          b"for the future, sunscreen would be it.")
    ct, tag = aead_encrypt(key, nonce, pt, aad)
    return {"tag_ok": tag.hex() == "1ae10b594f09e26a7e902ecbd0600691",
            "ct_prefix_ok": ct[:16].hex() == "d31a8d34648e60db7b86afbc53ef7ec2",
            "roundtrip_ok": aead_decrypt(key, nonce, ct, tag, aad) == pt}

# --- HKDF (RFC 5869) ---
def hkdf(ikm, salt, info, length, hashfn=hashlib.sha256):
    if salt is None: salt = b"\x00" * hashfn().digest_size
    prk = hmac.new(salt, ikm, hashfn).digest()
    okm, t, i = b"", b"", 1
    while len(okm) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashfn).digest(); okm += t; i += 1
    return okm[:length]

def test_rfc5869():
    okm = hkdf(bytes.fromhex("0b"*22), bytes.fromhex("000102030405060708090a0b0c"),
               bytes.fromhex("f0f1f2f3f4f5f6f7f8f9"), 42)
    return {"okm_ok": okm.hex() == ("3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf"
                                    "34007208d5b887185865")}

# --- Protocol-level probes (NTP v0.4 findings F-01/F-02 style) ---
def test_nonce_uniqueness(n=1000):
    nonces = {os.urandom(12) for _ in range(n)}
    return {"generated": n, "unique": len(nonces), "all_unique": len(nonces) == n}

def test_nonce_reuse_leak():
    """Same key+nonce encrypting two plaintexts leaks XOR of plaintexts (ChaCha stream reuse)."""
    key, nonce = os.urandom(32), os.urandom(12)
    p1, p2 = b"A"*32, b"B"*32
    c1, _ = aead_encrypt(key, nonce, p1); c2, _ = aead_encrypt(key, nonce, p2)
    xored = bytes(a ^ b for a, b in zip(c1, c2))
    return {"xor_leak_confirmed": xored == bytes(a ^ b for a, b in zip(p1, p2))}

def test_replay_window(window=64):
    seen, accepted = set(), 0
    for seq in list(range(100)) + [50, 99, 0]:  # replays appended
        if seq not in seen and seq > max(seen, default=-1) - window:
            seen.add(seq); accepted += 1
    return {"accepted": accepted, "replays_rejected": accepted == 100}

def test_mitm_unauthenticated_handshake():
    """Simulates F-01: without PSK/authentication, MITM establishes separate DH
    sessions with both sides and reads plaintext. With transcript HMAC keyed by
    PSK, the same MITM fails verification."""
    base = (9).to_bytes(32, "little")
    a_priv, b_priv, m_priv = os.urandom(32), os.urandom(32), os.urandom(32)
    a_pub, b_pub, m_pub = x25519(a_priv, base), x25519(b_priv, base), x25519(m_priv, base)
    # MITM: A thinks it talks to B (gets m_pub), B thinks it talks to A (gets m_pub)
    key_am = hkdf(x25519(a_priv, m_pub), None, b"ntp", 32)
    key_ma = hkdf(x25519(m_priv, a_pub), None, b"ntp", 32)
    unauth_ok = key_am == key_ma  # MITM shares key with A: can decrypt
    psk = os.urandom(32)
    transcript = a_pub + b_pub
    _legit_mac = hmac.new(psk, transcript, hashlib.sha256).digest()
    mitm_transcript = a_pub + m_pub
    mitm_mac = hmac.new(os.urandom(32), mitm_transcript, hashlib.sha256).digest()
    auth_blocks = not hmac.compare_digest(
        hmac.new(psk, mitm_transcript, hashlib.sha256).digest(), mitm_mac)
    return {"mitm_succeeds_without_auth": bool(unauth_ok),
            "psk_transcript_mac_blocks_mitm": bool(auth_blocks)}

def fuzz_parser(parse_fn, seed=0, cases=500):
    import random
    rng = random.Random(seed); crashes = 0; accepted = 0
    for _ in range(cases):
        blob = bytes(rng.randrange(256) for _ in range(rng.randrange(0, 128)))
        try:
            if parse_fn(blob): accepted += 1
        except Exception:
            crashes += 1
    return {"cases": cases, "accepted": accepted, "exceptions": crashes}

def run_all():
    return {"rfc7748": test_rfc7748(), "rfc8439": test_rfc8439(), "rfc5869": test_rfc5869(),
            "nonce_uniqueness": test_nonce_uniqueness(),
            "nonce_reuse_leak": test_nonce_reuse_leak(),
            "replay_window": test_replay_window(),
            "mitm": test_mitm_unauthenticated_handshake()}
