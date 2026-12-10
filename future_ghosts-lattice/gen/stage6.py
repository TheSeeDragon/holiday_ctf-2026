"""Stage 6, Redemption. Writes the portal's certificate and key, and the
judge's flag file, into container/redemption/build/. There is no CTFd
download: the challenge is the live box."""
import datetime, os
from common import CFG, DRBG, ROOT


def build():
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519
    rng = DRBG("stage6")
    ca_key = ed25519.Ed25519PrivateKey.from_private_bytes(rng.bytes(32))
    leaf_key = ec.derive_private_key(int.from_bytes(rng.bytes(32), "big") % (2**255) + 1, ec.SECP256R1())
    org = [x509.NameAttribute(NameOID.COUNTRY_NAME, "GB"),
           x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Scrooge & Marley")]
    ca_name = x509.Name(org + [x509.NameAttribute(NameOID.COMMON_NAME, "ScroogeMarley-Public-CA-2025")])
    host = "counting." + CFG["domain"]
    t0 = datetime.datetime(2026, 10, 1, tzinfo=datetime.timezone.utc)
    leaf = (x509.CertificateBuilder()
            .subject_name(x509.Name(org + [x509.NameAttribute(NameOID.COMMON_NAME, host)]))
            .issuer_name(ca_name).public_key(leaf_key.public_key()).serial_number(0x5C40_1225)
            .not_valid_before(t0).not_valid_after(t0.replace(year=2027, month=12))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(ca_key, None))
    out = os.path.join(ROOT, "container", "redemption", "build")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "counting.crt"), "wb") as f:
        f.write(leaf.public_bytes(ser.Encoding.PEM))
    with open(os.path.join(out, "counting.key"), "wb") as f:
        f.write(leaf_key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()))
    with open(os.path.join(out, "flag.txt"), "w") as f:
        f.write(CFG["stage6"]["flag"] + "\n")
    return out, None, {}


if __name__ == "__main__":
    print(build())
