"""Marley-KEM 1.0
Lightweight post-quantum key wrapping for Scrooge & Marley.
Supplied by Cheapside Cryptographic Consultants, November 2035.

"Same maths as ML-KEM, sized for the shop tills."

  ring      R_q = Z_q[X] / (X^N + 1)
  q = 3329, N = 16, K = 2, eta = 2
  public    rho (32 bytes, expands to the K x K matrix A), t = A s + e
  secret    s (K polynomials with coefficients in [-eta, eta])
  wrap      each 16-bit chunk of a 32-byte key is encrypted as one (u, v)

Pure Python, standard library only.
"""
import hashlib, json, os

Q, N, K, ETA, DU, DV = 3329, 16, 2, 2, 10, 4


# ---------------------------------------------------------------- ring arithmetic
def poly_mul(a, b):
    """Multiply in Z_q[X]/(X^N + 1). X^N wraps round to -1."""
    c = [0] * N
    for i in range(N):
        for j in range(N):
            if i + j < N:
                c[i + j] += a[i] * b[j]
            else:
                c[i + j - N] -= a[i] * b[j]
    return [x % Q for x in c]


def poly_add(a, b):
    return [(x + y) % Q for x, y in zip(a, b)]


def poly_sub(a, b):
    return [(x - y) % Q for x, y in zip(a, b)]


def compress(x, d):
    return ((x << d) + Q // 2) // Q % (1 << d)


def decompress(y, d):
    return (y * Q + (1 << (d - 1))) >> d


# ---------------------------------------------------------------- sampling
def expand_a(rho):
    """A[i][j] by rejection sampling 12-bit values from SHAKE128(rho || j || i)."""
    A = []
    for i in range(K):
        row = []
        for j in range(K):
            stream = hashlib.shake_128(rho + bytes([j, i])).digest(4 * N * 3)
            p, k = [], 0
            while len(p) < N:
                d1 = stream[k] | (stream[k + 1] & 0x0F) << 8
                d2 = stream[k + 1] >> 4 | stream[k + 2] << 4
                k += 3
                for d in (d1, d2):
                    if d < Q and len(p) < N:
                        p.append(d)
            row.append(p)
        A.append(row)
    return A


def cbd(seed, nonce):
    """Centred binomial noise with eta = 2, from SHAKE256(seed || nonce)."""
    bits = int.from_bytes(hashlib.shake_256(seed + bytes([nonce])).digest(N * ETA * 2 // 8), "little")
    out = []
    for i in range(N):
        a = sum(bits >> (4 * i + k) & 1 for k in range(ETA))
        b = sum(bits >> (4 * i + ETA + k) & 1 for k in range(ETA))
        out.append((a - b) % Q)
    return out


# ---------------------------------------------------------------- scheme
def keygen(d=None):
    d = d or os.urandom(32)
    g = hashlib.sha3_512(d).digest()
    rho, sigma = g[:32], g[32:]
    A = expand_a(rho)
    s = [cbd(sigma, i) for i in range(K)]
    e = [cbd(sigma, K + i) for i in range(K)]
    t = []
    for i in range(K):
        acc = e[i]
        for j in range(K):
            acc = poly_add(acc, poly_mul(A[i][j], s[j]))
        t.append(acc)
    return {"rho": rho.hex(), "t": t}, {"s": s}


def encrypt(pk, msg, coins):
    """Encrypt a 16-bit integer. coins: 32 random bytes."""
    A = expand_a(bytes.fromhex(pk["rho"]))
    r = [cbd(coins, i) for i in range(K)]
    e1 = [cbd(coins, K + i) for i in range(K)]
    e2 = cbd(coins, 2 * K)
    m = [(Q + 1) // 2 * (msg >> i & 1) for i in range(N)]
    u = []
    for i in range(K):
        acc = e1[i]
        for j in range(K):
            acc = poly_add(acc, poly_mul(A[j][i], r[j]))
        u.append([compress(x, DU) for x in acc])
    v = poly_add(e2, m)
    for i in range(K):
        v = poly_add(v, poly_mul(pk["t"][i], r[i]))
    return {"u": u, "v": [compress(x, DV) for x in v]}


def decrypt(sk, ct):
    u = [[decompress(x, DU) for x in p] for p in ct["u"]]
    w = [decompress(x, DV) for x in ct["v"]]
    for i in range(K):
        w = poly_sub(w, poly_mul(sk["s"][i], u[i]))
    return sum((1 if Q // 4 < x < 3 * Q // 4 else 0) << i for i, x in enumerate(w))


def wrap_key(pk, key, rand=os.urandom):
    """Wrap a 32-byte key as 16 ciphertexts, two bytes each."""
    assert len(key) == 32
    return [encrypt(pk, int.from_bytes(key[2 * i:2 * i + 2], "big"), rand(32)) for i in range(16)]


def unwrap_key(sk, cts):
    return b"".join(decrypt(sk, ct).to_bytes(2, "big") for ct in cts)


if __name__ == "__main__":
    pk, sk = keygen()
    key = os.urandom(32)
    assert unwrap_key(sk, wrap_key(pk, key)) == key
    print("self-test ok")
    print(json.dumps(pk)[:120] + " ...")
