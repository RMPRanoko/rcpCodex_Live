from pathlib import Path
import requests
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kam_v1 import sign_kam, IDENTITY_TYPE
from tam_v1 import sign_tam, SCOPE, CLAIM, pubkey_to_id, export_public_key_raw
import time

API = "http://127.0.0.1:8788/ingest"

BASE = Path(__file__).resolve().parent
SUBJ_STATE = BASE / "demo_subject.hex"
SIGNER_STATE = BASE / "demo_signer.key"  # raw 32-byte seed

def post(blob: bytes):
    r = requests.post(API, data=blob, headers={"Content-Type": "application/cbor"}, timeout=3)
    print(r.status_code, r.text)
    return r

def load_or_make_subject_id() -> bytes:
    if SUBJ_STATE.exists():
        return bytes.fromhex(SUBJ_STATE.read_text().strip())
    subj_priv = Ed25519PrivateKey.generate()
    subj_pub_raw = export_public_key_raw(subj_priv.public_key())
    subj_id = pubkey_to_id(subj_pub_raw)
    SUBJ_STATE.write_text(subj_id.hex())
    return subj_id

def load_or_make_signer() -> Ed25519PrivateKey:
    if SIGNER_STATE.exists():
        seed = SIGNER_STATE.read_bytes()
        return Ed25519PrivateKey.from_private_bytes(seed)
    signer = Ed25519PrivateKey.generate()
    # Ed25519PrivateKey.private_bytes needs encoding; simplest: store raw private bytes via private_bytes()
    # cryptography exposes raw private bytes via private_bytes with Raw format:
    from cryptography.hazmat.primitives import serialization
    seed = signer.private_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PrivateFormat.Raw,
        encryption_algorithm=serialization.NoEncryption(),
    )
    SIGNER_STATE.write_bytes(seed)
    return signer

def main():
    subject_id = load_or_make_subject_id()
    signer_priv = load_or_make_signer()

    print("Subject:", subject_id.hex())

    kam = sign_kam(
        signer_priv,
        identity_type=IDENTITY_TYPE["OPERATOR"],
        expires_in_sec=24 * 3600,
        label="ops-demo-fixed",
        meta={"zone": "north", "role": 9, "svc": [1, 2, 3]},
    )

    print("Posting KAM...")
    post(kam.encode())

    tam = sign_tam(
        signer_priv,
        scope=SCOPE["REGIONAL"],
        claim_type=CLAIM["VOUCH"],
        subject_id=subject_id,
        confidence=95,
        expires_in_sec=6 * 3600,
        note=f"fixed subject vouch {int(time.time())}",
        params={"zone": "north", "role": 2},
    )

    print("Posting TAM...")
    post(tam.encode())

if __name__ == "__main__":
    main()
