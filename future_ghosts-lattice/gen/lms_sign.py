"""LMS key generation and signing for the generator only (RFC 8554 with the
SP 800-208 pseudorandom key derivation). Players never get this file."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "text"))
from lms_verify import (sha, u32, u16, u8, chain, digits, N, W, P, H, D_PBLC, D_LEAF, D_INTR,
                        LMS_SHA256_M32_H5, LMOTS_SHA256_N32_W4)


class LMSKey:
    def __init__(self, I, seed):
        self.I, self.seed = I, seed
        self.leaves = [self._ots_pub(q) for q in range(2 ** H)]
        self.T = {}
        for r in range(2 ** H, 2 ** (H + 1)):
            self.T[r] = sha(I, u32(r), u16(D_LEAF), self.leaves[r - 2 ** H])
        for r in range(2 ** H - 1, 0, -1):
            self.T[r] = sha(I, u32(r), u16(D_INTR), self.T[2 * r], self.T[2 * r + 1])
        self.pub = u32(LMS_SHA256_M32_H5) + u32(LMOTS_SHA256_N32_W4) + I + self.T[1]

    def _x(self, q, i):
        return sha(self.I, u32(q), u16(i), u8(0xFF), self.seed)

    def _ots_pub(self, q):
        z = [chain(self.I, q, i, 0, (1 << W) - 1, self._x(q, i)) for i in range(P)]
        return sha(self.I, u32(q), u16(D_PBLC), *z)

    def sign(self, q, msg, C):
        a = digits(self.I, q, C, msg)
        y = b"".join(chain(self.I, q, i, 0, a[i], self._x(q, i)) for i in range(P))
        ots = u32(LMOTS_SHA256_N32_W4) + C + y
        path, node = [], 2 ** H + q
        while node > 1:
            path.append(self.T[node ^ 1])
            node //= 2
        return u32(q) + ots + u32(LMS_SHA256_M32_H5) + b"".join(path)
