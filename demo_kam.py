# demo_kam.py
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from kam_v1 import sign_kam, verify_kam, IDENTITY_TYPE

def main():
    priv = Ed25519PrivateKey.generate()

    kam = sign_kam(
        priv,
        identity_type=IDENTITY_TYPE["NODE"],
        expires_in_sec=24 * 3600,
        label="north-ridge-gw",
        meta={"zone": "north", "role": 2, "svc": [1, 2, 3]},
    )

    ok = verify_kam(kam)
    print("verify_kam:", ok)
    print("kid:", kam.kid.hex())
    print("label:", kam.lbl)
    print("meta:", kam.meta)

if __name__ == "__main__":
    main()
