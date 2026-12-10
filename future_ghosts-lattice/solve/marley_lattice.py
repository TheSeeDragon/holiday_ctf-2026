"""Primal lattice attack on Marley-KEM's public key (Kannan embedding + LLL).

t = A s + e (mod q) is 32 linear equations in 32 small unknowns once each ring
product is written as a negacyclic matrix. The vector (e, s, 1) is very short
in the lattice below, so LLL finds it.
"""
from fpylll import IntegerMatrix, LLL, BKZ

Q, N, K = 3329, 16, 2


def negacyclic(a):
    """Matrix R with R @ coeffs(b) = coeffs(a * b) in Z_q[X]/(X^N + 1)."""
    R = [[0] * N for _ in range(N)]
    for j in range(N):          # column j = a * X^j
        for i in range(N):
            k = i + j
            if k < N:
                R[k][j] = a[i]
            else:
                R[k - N][j] = -a[i]
    return R


def recover_secret(A, t):
    m = K * N                    # equations (one per coefficient of t)
    n = K * N                    # unknowns (coefficients of s)
    M = [[0] * n for _ in range(m)]
    for i in range(K):
        for j in range(K):
            R = negacyclic(A[i][j])
            for r in range(N):
                for c in range(N):
                    M[i * N + r][j * N + c] = R[r][c]
    tv = [x for p in t for x in p]
    dim = m + n + 1
    B = IntegerMatrix(dim, dim)
    for i in range(m):
        B[i, i] = Q
    for k in range(n):
        for i in range(m):
            B[m + k, i] = M[i][k]
        B[m + k, m + k] = 1
    for i in range(m):
        B[dim - 1, i] = -tv[i]
    B[dim - 1, dim - 1] = 1
    for reduce in (lambda: LLL.reduction(B), lambda: BKZ.reduction(B, BKZ.Param(20))):
        reduce()
        for row in range(dim):
            v = [B[row, c] for c in range(dim)]
            if abs(v[-1]) == 1:
                v = [x * v[-1] for x in v]
                s, e = v[m:m + n], v[:m]
                if max(map(abs, s + e)) <= 2:
                    return [s[j * N:(j + 1) * N] for j in range(K)]
    raise RuntimeError("no short vector found")
