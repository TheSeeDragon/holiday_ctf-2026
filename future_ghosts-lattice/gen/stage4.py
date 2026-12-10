"""Stage 4, The new lock. Marley-KEM with N = 16: the archive key is wrapped
with a public key whose secret falls to LLL in a 65-dimension lattice."""
import importlib.util, json, os
from common import CFG, DRBG, ROOT, targz

TEXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "text")
spec = importlib.util.spec_from_file_location("marley_kem", os.path.join(TEXT, "marley_kem.py"))
mk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mk)
AAD = b"Scrooge & Marley ledger archive 2035"


def build():
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    rng = DRBG("stage4")
    pk, sk = mk.keygen(rng.bytes(32))
    key = rng.bytes(32)
    wrapped = mk.wrap_key(pk, key, rand=rng.bytes)
    assert mk.unwrap_key(sk, wrapped) == key
    plain = open(os.path.join(TEXT, "stage4_archive.txt"), "rb").read()
    assert CFG["stage4"]["flag"].encode() in plain
    nonce = rng.bytes(12)
    enc = nonce + AESGCM(key).encrypt(nonce, plain, AAD)
    rd = lambda n: open(os.path.join(TEXT, n), "rb").read()
    files = [("new-lock/README.txt", rd("stage4_README.txt")),
             ("new-lock/MARLEY-KEM.txt", rd("stage4_MARLEY-KEM.txt")),
             ("new-lock/marley_kem.py", rd("marley_kem.py")),
             ("new-lock/open_archive.py", rd("open_archive.py")),
             ("new-lock/keys/sm-archive-2035.pub.json", (json.dumps(pk, indent=1) + "\n").encode()),
             ("new-lock/archive/ledger-2035.wrap.json", (json.dumps(wrapped) + "\n").encode()),
             ("new-lock/archive/ledger-2035.enc", enc)]
    out = os.path.join(ROOT, "challenges", "stage4_new-lock.tar.gz")
    return out, targz(out, files), {"s": sk["s"]}


if __name__ == "__main__":
    print(build()[:2])
