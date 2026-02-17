# demo_joined.py
from __future__ import annotations

import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kam_v1 import sign_kam, IDENTITY_TYPE
from tam_v1 import sign_tam, SCOPE, CLAIM, pubkey_to_id, export_public_key_raw
from keyring import Keyring, verify_tam_with_keyring


def main():
    # 1) Create a signer (operator/gateway) identity
    signer_priv = Ed25519PrivateKey.generate()
    signer_pub_raw = export_public_key_raw(signer_priv.public_key())
    signer_kid = pubkey_to_id(signer_pub_raw)  # NOTE: uses tam_v1's derivation (blake2s)

    # 2) Create KAM for that signer and ingest into keyring
    kam = sign_kam(
        signer_priv,
        identity_type=IDENTITY_TYPE["OPERATOR"],
        expires_in_sec=24 * 3600,
        label="ops-01",
        meta={"zone": "north", "role": 9, "svc": [1, 2, 3]},
    )

    kr = Keyring()
    ok, reason, kid = kr.ingest_kam_bytes(kam.encode())
    print("ingest_kam:", ok, reason, "kid:", kid.hex() if kid else None)

    # Sanity: the KAM kid should match the TAM signer_id derivation
    # In our current code, both kam_v1 and tam_v1 use blake2s(pubkey)->32 bytes.
    print("signer_kid (from pubkey):", signer_kid.hex())
    print("kam.kid:", kam.kid.hex())

    # 3) Create a subject identity (pretend it’s a relay node)
    subject_priv = Ed25519PrivateKey.generate()
    subject_pub_raw = export_public_key_raw(subject_priv.public_key())
    subject_id = pubkey_to_id(subject_pub_raw)

    # 4) Sign a TAM (VOUCH) about that subject
    tam = sign_tam(
        signer_priv,
        scope=SCOPE["REGIONAL"],
        claim_type=CLAIM["VOUCH"],
        subject_id=subject_id,
        confidence=95,
        expires_in_sec=6 * 3600,
        note="field relay - vetted",
        params={"zone": "north", "role": 2, "caps": [1, 2]},
    )

    # 5) Verify the TAM using only keyring lookup (tam.sid -> pubkey)
    ok2, reason2 = verify_tam_with_keyring(tam, kr)
    print("verify_tam_with_keyring:", ok2, reason2)

    # 6) Demonstrate failure if signer KAM expires (simulate)
    # (we won’t actually wait; just show how it would work)
    print("keyring entry exp:", kr.get_entry(tam.sid).exp)
    print("now:", int(time.time()))

if __name__ == "__main__":
    main()
