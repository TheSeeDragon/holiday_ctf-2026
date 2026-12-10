"""Reference solve for stage 4: recover Marley-KEM's secret key with LLL, then
open the archive with S&M's own tool."""
import json, os, subprocess, sys, tarfile, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from marley_lattice import recover_secret

ARCHIVE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "challenges", "stage4_new-lock.tar.gz")
work = tempfile.mkdtemp()
tarfile.open(ARCHIVE).extractall(work, filter="data")
base = os.path.join(work, "new-lock")
sys.path.insert(0, base)
import marley_kem as mk

pk = json.load(open(os.path.join(base, "keys", "sm-archive-2035.pub.json")))
s = recover_secret(mk.expand_a(bytes.fromhex(pk["rho"])), pk["t"])
sk = os.path.join(work, "sk.json")
json.dump({"s": [[x % mk.Q for x in p] for p in s]}, open(sk, "w"))
print("secret s:", s)
out = subprocess.run([sys.executable, os.path.join(base, "open_archive.py"), sk], capture_output=True, text=True).stdout
flag = next(l for l in out.splitlines() if "Flag{" in l).split(": ")[1]
print(flag)
assert flag == "Flag{t1ny_l4tt1c3_n0_m0urn3r5}"
