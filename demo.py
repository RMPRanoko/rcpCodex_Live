# demo.py
from tam_v1 import (
    generate_ed25519_keypair,
    export_public_key_raw,
    pubkey_to_id,
    sign_tam,
    verify_tam,
    TAM,
    SCOPE,
    CLAIM,
)
from replay_guard import ReplayGuard
from tam_store import TAMStore

def main():
    # Create signer identity (operator/gateway)
    priv, pub = generate_ed25519_keypair()
    pub_raw = export_public_key_raw(pub)
    signer_id = pubkey_to_id(pub_raw)

    # Create a "subject" node identity (pretend node pubkey known)
    subj_priv, subj_pub = generate_ed25519_keypair()
    subj_id = pubkey_to_id(export_public_key_raw(subj_pub))

    # Sign a VOUCH claim: signer vouches for subject
    tam = sign_tam(
        priv,
        scope=SCOPE["REGIONAL"],
        claim_type=CLAIM["VOUCH"],
        subject_id=subj_id,
        confidence=90,
        expires_in_sec=6 * 3600,
        note="known relay at north ridge",
        params={"zone": "north"},
    )

    # Verify signature (control center would look up pubkey for signer_id)
    ok = verify_tam(tam, pub)
    print("verify:", ok, "signer_id:", signer_id.hex(), "subject:", subj_id.hex())

    # Replay/expiry check
    rg = ReplayGuard(max_ids=10000)
    decision = rg.check(msg_id=tam.id, ts=tam.ts, exp=tam.exp)
    print("replay_guard:", decision.ok, decision.reason)

    # Store it
    store = TAMStore("tam.db")
    store.put(tam)
    print("stored:", tam.id.hex())

    # Decode from storage
    blob = store.get(tam.id)
    tam2 = TAM.decode(blob)
    print("decoded claim type:", tam2.ct, "confidence:", tam2.cnf, "note:", tam2.note)

if __name__ == "__main__":
    main()
