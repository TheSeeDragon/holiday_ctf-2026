"""Reference solve for stage 5: forge a Strongroom firmware signature from a
reused LMS one-time key.

1. Group the release signatures by leaf q. Leaf 18 signed four images.
2. For each Winternitz chain i, keep the signature with the lowest digit:
   its y value lets us walk forward to any digit at or above it.
3. Build a new image (version 7.4.0) and try randomizers C until every digit
   of the new hash (checksum included) is at or above those minimums.
4. Walk each chain forward, reuse leaf 18's auth path, verify, and push.

Usage: python3 solve_stage5.py [HOST PORT] [stage5 archive]
"""
import hashlib, os, struct, subprocess, sys, tarfile, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
HOST, PORT = (args[0], args[1]) if len(args) >= 2 else (None, None)
ARCHIVE = args[2] if len(args) >= 3 else os.path.join(HERE, "..", "challenges", "stage5_gravestone.tar.gz")
work = tempfile.mkdtemp()
tarfile.open(ARCHIVE).extractall(work, filter="data")
base = os.path.join(work, "gravestone")
sys.path.insert(0, os.path.join(base, "tools"))
import lms_verify as lv

pub = open(os.path.join(base, "keys", "strongroom-signing.pub"), "rb").read()
I = pub[8:24]
fwdir = os.path.join(base, "firmware")
by_leaf = {}
for f in sorted(os.listdir(fwdir)):
    if f.endswith(".sig"):
        sig = open(os.path.join(fwdir, f), "rb").read()
        fw = open(os.path.join(fwdir, f[:-4] + ".fw"), "rb").read()
        assert lv.verify(pub, fw, sig)
        q, ots, path = lv.parse_sig(sig)
        by_leaf.setdefault(q, []).append((fw, ots, path))
print({q: len(v) for q, v in by_leaf.items() if len(v) > 1}, "leaves used more than once")
q = max(by_leaf, key=lambda k: len(by_leaf[k]))
mins, ymin = [16] * lv.P, [None] * lv.P
for fw, ots, path in by_leaf[q]:
    C = ots[4:36]
    for i, d in enumerate(lv.digits(I, q, C, fw)):
        if d < mins[i]:
            mins[i], ymin[i] = d, ots[36 + 32 * i: 36 + 32 * (i + 1)]
path = by_leaf[q][0][2]

payload = b"OLD JOE WAS HERE. " * 200
head = (f"SMVAULT-FW 1\nmodel: Strongroom S2\nvendor: Scrooge & Marley Facilities\nversion: 7.4.0\n"
        f"date: 2035-12-25\nnotes: Rag and bone\nsize: {len(payload)}\n"
        f"sha256: {hashlib.sha256(payload).hexdigest()}\n---\n").encode()
fw = head + payload
prefix = hashlib.sha256(I + struct.pack(">IH", q, lv.D_MESG))
t0, tries = time.time(), 0
while True:
    tries += 1
    C = tries.to_bytes(32, "big")
    h = prefix.copy(); h.update(C); h.update(fw)
    Q = h.digest()
    # quick reject on the first message digits before computing the checksum
    if any(lv.coef(Q, i) < mins[i] for i in range(8)):
        continue
    a = [lv.coef(Q + lv.cksm(Q), i) for i in range(lv.P)]
    if all(x >= m for x, m in zip(a, mins)):
        break
print(f"found C after {tries} tries in {time.time() - t0:.1f} s")
y = b"".join(lv.chain(I, q, i, mins[i], a[i], ymin[i]) for i in range(lv.P))
sig = (struct.pack(">I", q) + struct.pack(">I", lv.LMOTS_SHA256_N32_W4) + C + y
       + struct.pack(">I", lv.LMS_SHA256_M32_H5) + b"".join(path))
assert lv.verify(pub, fw, sig)
open(os.path.join(work, "forged.fw"), "wb").write(fw)
open(os.path.join(work, "forged.sig"), "wb").write(sig)
print("forged signature verifies:", os.path.join(work, "forged.fw"))
if HOST:
    out = subprocess.run([sys.executable, os.path.join(base, "tools", "strongroom_push.py"), HOST, PORT,
                          os.path.join(work, "forged.fw"), os.path.join(work, "forged.sig")],
                         capture_output=True, text=True).stdout
    print(out)
    assert "Flag{th3_st4t3_d1d_n0t_p3rs1st}" in out
