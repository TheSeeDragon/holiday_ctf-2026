"""The legacy ledger service (SM-05): certificates and the HTTP traffic in the
harvested TLS 1.2 session. Stage 1 captures it, stage 3 decrypts it."""
import datetime, json
from common import CFG, DRBG, ledger_rsa, rsa_private_key


def certs():
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ed25519
    rng = DRBG("ledger-ca")
    ca_key = ed25519.Ed25519PrivateKey.from_private_bytes(rng.bytes(32))
    p, q = ledger_rsa()
    leaf_key = rsa_private_key(p, q)
    org = [x509.NameAttribute(NameOID.COUNTRY_NAME, "GB"),
           x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Scrooge & Marley")]
    ca_name = x509.Name(org + [x509.NameAttribute(NameOID.COMMON_NAME, "Scrooge & Marley Internal CA")])
    host = "ledger." + CFG["domain"]
    leaf_name = x509.Name(org + [x509.NameAttribute(NameOID.COMMON_NAME, host)])
    t0 = datetime.datetime(2021, 3, 1, tzinfo=datetime.timezone.utc)
    ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name)
          .public_key(ca_key.public_key()).serial_number(0x5C40_0001)
          .not_valid_before(t0).not_valid_after(t0.replace(year=2031))
          .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
          .sign(ca_key, None))
    t1 = datetime.datetime(2024, 11, 18, tzinfo=datetime.timezone.utc)
    leaf = (x509.CertificateBuilder().subject_name(leaf_name).issuer_name(ca_name)
            .public_key(leaf_key.public_key()).serial_number(0x5C40_0A17)
            .not_valid_before(t1).not_valid_after(t1.replace(year=2027))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName(host)]), critical=False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(True, False, True, False, False, False, False, False, False), critical=True)
            .sign(ca_key, None))
    der = ser.Encoding.DER
    return leaf.public_bytes(der), ca.public_bytes(der), leaf_key


def http_exchanges():
    host = "ledger." + CFG["domain"]
    flag = CFG["stage3"]["flag"]
    ua = "SMLedgerDesktop/4.1.7 (Windows NT 10.0)"
    login = json.dumps({"client": "FEZZIWIG", "user": "dick.wilkins", "password": "Domestic-Ball-1843"})
    r1 = (f"POST /api/v1/login HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {ua}\r\n"
          f"Content-Type: application/json\r\nContent-Length: {len(login)}\r\n\r\n{login}")
    tok = DRBG("ledger-token").bytes(24).hex()
    b1 = json.dumps({"ok": True, "token": tok, "client": "Fezziwig & Co.", "expires": "2026-12-25T00:00:00Z"})
    s1 = (f"HTTP/1.1 200 OK\r\nServer: SMLedger/2.3\r\nContent-Type: application/json\r\n"
          f"Content-Length: {len(b1)}\r\n\r\n{b1}")
    r2 = (f"GET /api/v1/statements/2026-12 HTTP/1.1\r\nHost: {host}\r\nUser-Agent: {ua}\r\n"
          f"Authorization: Bearer {tok}\r\nAccept: text/plain\r\n\r\n")
    stmt = "\n".join([
        "SCROOGE & MARLEY, COUNTING HOUSE, CORNHILL, LONDON",
        "Statement of account: Fezziwig & Co., warehouse, 14 Cheapside",
        "Period: 1 to 24 December 2026",
        "",
        "Date        Item                                   Amount (GBP)",
        "01 Dec      Opening balance                           18,420.00",
        "03 Dec      Interest at 9.5% (compounded weekly)       1,312.44",
        "09 Dec      Late payment charge                          250.00",
        "17 Dec      Payment received, thank you             -10,000.00",
        "23 Dec      Christmas Eve candle levy                     12.00",
        "24 Dec      Closing balance                           9,994.44",
        "",
        "Collateral held: deeds to the Cheapside warehouse.",
        "Payment due 31 December 2026. No extension will be granted.",
        "",
        "Reference for all queries: " + flag,
        "E. Scrooge",
        "",
    ])
    s2 = (f"HTTP/1.1 200 OK\r\nServer: SMLedger/2.3\r\nContent-Type: text/plain; charset=utf-8\r\n"
          f"Content-Length: {len(stmt.encode())}\r\n\r\n{stmt}")
    return [(r1.encode(), s1.encode()), (r2.encode(), s2.encode())]
