"""LMS signature verification (RFC 8554, NIST SP 800-208).

Vendored into the Strongroom S2 update service by Scrooge & Marley.
Supports LMS_SHA256_M32_H5 with LMOTS_SHA256_N32_W4. Standard library only.

Public key:  u32 lms_type || u32 ots_type || I (16) || T[1] (32)
Signature:   u32 q || LM-OTS signature || u32 lms_type || path (H x 32)
LM-OTS sig:  u32 ots_type || C (32) || y[0..p-1] (p x 32)
"""
import hashlib, struct

LMS_SHA256_M32_H5 = 0x00000005
LMOTS_SHA256_N32_W4 = 0x00000003
N, W, P, LS, H = 32, 4, 67, 4, 5
D_PBLC, D_MESG, D_LEAF, D_INTR = 0x8080, 0x8181, 0x8282, 0x8383


def sha(*parts):
    h = hashlib.sha256()
    for x in parts:
        h.update(x)
    return h.digest()


def u32(x): return struct.pack(">I", x)
def u16(x): return struct.pack(">H", x)
def u8(x): return struct.pack(">B", x)


def coef(s, i, w=W):
    """The i-th w-bit digit of byte string s, most significant first."""
    return (s[i * w // 8] >> (8 - (w * (i % (8 // w)) + w))) & ((1 << w) - 1)


def cksm(s):
    total = sum((1 << W) - 1 - coef(s, i) for i in range(N * 8 // W))
    return u16(total << LS)


def digits(I, q, C, msg):
    """The p Winternitz digits that the one-time key at leaf q signs for msg."""
    Q = sha(I, u32(q), u16(D_MESG), C, msg)
    Qc = Q + cksm(Q)
    return [coef(Qc, i) for i in range(P)]


def chain(I, q, i, start, end, tmp):
    """Apply the chain hash for steps start..end-1 to tmp."""
    for j in range(start, end):
        tmp = sha(I, u32(q), u16(i), u8(j), tmp)
    return tmp


def ots_candidate(I, q, ots_sig, msg):
    """Recompute the one-time public key from a LM-OTS signature (RFC 8554 4.6)."""
    if struct.unpack(">I", ots_sig[:4])[0] != LMOTS_SHA256_N32_W4 or len(ots_sig) != 4 + N + P * N:
        raise ValueError("bad LM-OTS signature")
    C = ots_sig[4:4 + N]
    a = digits(I, q, C, msg)
    z = [chain(I, q, i, a[i], (1 << W) - 1, ots_sig[4 + N + i * N: 4 + N + (i + 1) * N]) for i in range(P)]
    return sha(I, u32(q), u16(D_PBLC), *z)


def parse_sig(sig):
    q = struct.unpack(">I", sig[:4])[0]
    ots_len = 4 + N + P * N
    ots = sig[4:4 + ots_len]
    rest = sig[4 + ots_len:]
    if struct.unpack(">I", rest[:4])[0] != LMS_SHA256_M32_H5 or len(rest) != 4 + H * N:
        raise ValueError("bad LMS signature")
    path = [rest[4 + k * N: 4 + (k + 1) * N] for k in range(H)]
    return q, ots, path


def verify(pub, msg, sig):
    """True if sig is a valid LMS signature on msg under pub."""
    try:
        lms_type, ots_type = struct.unpack(">II", pub[:8])
        if lms_type != LMS_SHA256_M32_H5 or ots_type != LMOTS_SHA256_N32_W4 or len(pub) != 8 + 16 + N:
            return False
        I, root = pub[8:24], pub[24:]
        q, ots, path = parse_sig(sig)
        if q >= 1 << H:
            return False
        node = 2 ** H + q
        tmp = sha(I, u32(node), u16(D_LEAF), ots_candidate(I, q, ots, msg))
        for sib in path:
            if node % 2:
                tmp = sha(I, u32(node // 2), u16(D_INTR), sib, tmp)
            else:
                tmp = sha(I, u32(node // 2), u16(D_INTR), tmp, sib)
            node //= 2
        return tmp == root
    except (ValueError, struct.error, IndexError):
        return False
