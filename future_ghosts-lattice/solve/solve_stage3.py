"""Reference solve for stage 3.

1. Pull the ledger certificate out of the stage 1 capture and read N.
2. Ask Old Joe's machine for readings, recover the order r of a mod N with
   continued fractions, and split N with gcd(a^(r/2) - 1, N).
3. Rebuild the RSA private key, write it as PEM for Wireshark, and decrypt the
   TLS 1.2 session here as well to print the flag.

Usage: python3 solve_stage3.py [HOST] [PORT] [stage1 archive]
"""
import hashlib, hmac, math, os, socket, struct, sys, tarfile
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from pcaplib import tcp_streams, assemble, tls_records, handshakes

HOST = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 1843
ARCHIVE = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "..", "challenges", "stage1_harvest.tar.gz")
LEDGER = "198.51.100.12"

# ---- 1. N from the certificate
pcap = tarfile.open(ARCHIVE).extractfile("harvest/oldjoe_ludgate_2026-12-24.pcap").read()
streams = tcp_streams(pcap)
ck = next(k for k in streams if k[2] == LEDGER and k[3] == 443)
cli = tls_records(assemble(streams[ck]))
srv = tls_records(assemble(streams[(ck[2], ck[3], ck[0], ck[1])]))
shs, chs = handshakes(srv), handshakes(cli)
cert_msg = next(b for t, b in shs if t == 11)
leaf = cert_msg[6:6 + int.from_bytes(cert_msg[3:6], "big")]
from cryptography import x509
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import rsa, padding
pub = x509.load_der_x509_certificate(leaf).public_key().public_numbers()
N, E = pub.n, pub.e
print(f"N: {N.bit_length()} bits, e = {E}")

# ---- 2. Shor's classical half
sock = socket.create_connection((HOST, PORT), timeout=30)
f = sock.makefile("rw", newline="\n")


def prompt():
    buf = ""
    while not buf.endswith("\n> "):
        ch = f.read(1)
        if not ch:
            raise SystemExit("connection closed: " + buf)
        buf += ch
    return buf[:-3]


def ask(line):
    f.write(line + "\n"); f.flush()
    return prompt()


prompt()
print(ask(f"N {N}").strip())
M = 2 * N.bit_length()


def denominators(y):
    """Denominators of the continued-fraction convergents of y / 2^M below N."""
    x = Fraction(y, 1 << M)
    h0, h1, k0, k1 = 0, 1, 1, 0
    while True:
        a = x.numerator // x.denominator
        h0, h1, k0, k1 = h1, a * h1 + h0, k1, a * k1 + k0
        if k1 >= N:
            return
        yield k1
        frac = x - a
        if frac == 0:
            return
        x = 1 / frac


runs = 0
p = None
for a in range(2, 200):
    if math.gcd(a, N) != 1:
        continue
    found, r = [], None
    for _ in range(8):
        reply = ask(f"a {a}")
        runs += 1
        if "reading y = " not in reply:
            sock.close()
            sock = socket.create_connection((HOST, PORT), timeout=30)
            f = sock.makefile("rw", newline="\n"); prompt(); ask(f"N {N}")
            continue
        y = int(reply.split("reading y = ")[1])
        ds = [d for d in denominators(y) if d > 1]
        for d in ds:
            for c in [d] + [d * g // math.gcd(d, g) for g in found]:
                if pow(a, c, N) == 1:
                    r = c
                    break
            if r:
                break
        if r:
            break
        if ds:
            found.append(ds[-1])
    if not r:
        print(f"a = {a}: no order found, next base")
        continue
    # reduce to the true order
    for pr in (2, 3, 5, 7):
        while r % pr == 0 and pow(a, r // pr, N) == 1:
            r //= pr
    print(f"a = {a}: order r has {r.bit_length()} bits, {'even' if r % 2 == 0 else 'odd'}")
    if r % 2:
        continue
    x = pow(a, r // 2, N)
    if x == N - 1:
        print("  a^(r/2) = -1 mod N, unlucky base")
        continue
    g = math.gcd(x - 1, N)
    if 1 < g < N:
        p = g
        break
f.write("quit\n"); f.flush(); sock.close()
q = N // p
assert p * q == N
print(f"Factored N after {runs} runs")

# ---- 3. key and decryption
d = pow(E, -1, (p - 1) * (q - 1))
key = rsa.RSAPrivateNumbers(p, q, d, d % (p - 1), d % (q - 1), pow(q, -1, p),
                            rsa.RSAPublicNumbers(E, N)).private_key()
out = os.path.join(HERE, "out")
os.makedirs(out, exist_ok=True)
pem = os.path.join(out, "ledger_key.pem")
open(pem, "wb").write(key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.TraditionalOpenSSL,
                                        ser.NoEncryption()))
print(f"Wrote {pem}. In Wireshark: Preferences > RSA Keys, or")
print(f"  tshark -r <pcap> -o 'uat:rsa_keys:\"{pem}\",\"\"' -q -z follow,tls,ascii,<stream>")

ch = next(b for t, b in chs if t == 1)
sh = next(b for t, b in shs if t == 2)
cke = next(b for t, b in chs if t == 16)
pms = key.decrypt(cke[2:], padding.PKCS1v15())


def prf(secret, label, seed, n):
    out, a = b"", label + seed
    while len(out) < n:
        a = hmac.new(secret, a, hashlib.sha256).digest()
        out += hmac.new(secret, a + label + seed, hashlib.sha256).digest()
    return out[:n]


cr, sr = ch[2:34], sh[2:34]
ms = prf(pms, b"master secret", cr + sr, 48)
kb = prf(ms, b"key expansion", sr + cr, 40)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
aead, salt = AESGCM(kb[16:32]), kb[36:40]
seq, plain, started = 0, b"", False
for t, body in srv:  # server records after ChangeCipherSpec are encrypted
    if t == 20:
        started = True; continue
    if not started:
        continue
    nonce = salt + body[:8]
    aad = seq.to_bytes(8, "big") + bytes([t]) + b"\x03\x03" + struct.pack(">H", len(body) - 24)
    pt = aead.decrypt(nonce, body[8:], aad)
    seq += 1
    if t == 23:
        plain += pt
flag = next(l for l in plain.decode().splitlines() if "Flag{" in l).split("queries: ")[1]
print(flag)
assert flag == "Flag{wh4t_0ld_j03_h4rv3st3d}"
