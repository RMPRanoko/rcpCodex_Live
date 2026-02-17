# post_demo.py
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import requests

from kam_v1 import sign_kam, IDENTITY_TYPE
from tam_v1 import sign_tam, SCOPE, CLAIM, pubkey_to_id, export_public_key_raw

API = "http://127.0.0.1:8788/ingest"

def post(blob: bytes):
    r = requests.post(API, data=blob, headers={"Content-Type": "application/cbor"})
    print(r.status_code, r.text)

def main():
    # Signer (operator)
    signer_priv = Ed25519PrivateKey.generate()
    signer_pub_raw = export_public_key_raw(signer_priv.public_key())
    signer_id = pubkey_to_id(signer_pub_raw)

    kam = sign_kam(
        signer_priv,
        identity_type=IDENTITY_TYPE["OPERATOR"],
        expires_in_sec=24 * 3600,
        label="ops-demo",
        meta={"zone": "north", "role": 9, "svc": [1, 2, 3]},
    )

    print("Posting KAM...")
    post(kam.encode())

    # Subject node
    subject_priv = Ed25519PrivateKey.generate()
    subject_pub_raw = export_public_key_raw(subject_priv.public_key())
    subject_id = pubkey_to_id(subject_pub_raw)

    tam = sign_tam(
        signer_priv,
        scope=SCOPE["REGIONAL"],
        claim_type=CLAIM["VOUCH"],
        subject_id=subject_id,
        confidence=95,
        expires_in_sec=6 * 3600,
        note="demo relay node",
        params={"zone": "north", "role": 2},
    )

    print("Posting TAM...")
    post(tam.encode())

if __name__ == "__main__":
    main()
