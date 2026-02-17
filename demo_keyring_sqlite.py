# demo_keyring_sqlite.py
from __future__ import annotations

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kam_v1 import sign_kam, IDENTITY_TYPE
from tam_v1 import sign_tam, SCOPE, CLAIM, TAM
from keyring_store import KeyringStore

from tam_v1 import verify_tam  # raw verify (needs pubkey)
from keyring_store import KeyringStore


def verify_tam_with_store(tam: TAM, store: KeyringStore):
    pub = store.resolve_pubkey(tam.sid)
    if pub is None:
        return False, "unknown_or_expired_signer_kam"
    return (True, "ok") if verify_tam(tam, pub) else (False, "bad_sig")


def main():
    store = KeyringStore("mcn.db")

    signer_priv = Ed25519PrivateKey.generate()

    kam = sign_kam(
        signer_priv,
        identity_type=IDENTITY_TYPE["OPERATOR"],
        expires_in_sec=24 * 3600,
        label="ops-01",
        meta={"zone": "north", "role": 9, "svc": [1, 2, 3]},
    )

    ok, reason, kid = store.ingest_kam_bytes(kam.encode())
    print("ingest_kam:", ok, reason, "kid:", kid.hex() if kid else None)
    print("keyring count:", store.count())

    # Subject
    subject_priv = Ed25519PrivateKey.generate()
    subject_kam = sign_kam(
        subject_priv,
        identity_type=IDENTITY_TYPE["NODE"],
        expires_in_sec=24 * 3600,
        label="relay-07",
        meta={"zone": "north", "role": 2, "svc": [1, 2]},
    )
    store.ingest_kam_bytes(subject_kam.encode())

    # TAM: signer vouches for subject
    tam = sign_tam(
        signer_priv,
        scope=SCOPE["REGIONAL"],
        claim_type=CLAIM["VOUCH"],
        subject_id=subject_kam.kid,
        confidence=92,
        expires_in_sec=6 * 3600,
        note="relay vetted",
        params={"zone": "north"},
    )

    ok2, reason2 = verify_tam_with_store(tam, store)
    print("verify_tam_with_store:", ok2, reason2)

    # Purge expired (should be 0)
    purged = store.purge_expired()
    print("purged:", purged)


if __name__ == "__main__":
    main()
