"""Stage 3, Old Joe's quantum shop. Writes the player bundle and the oracle's
secrets file. The ledger session itself is in the stage 1 capture."""
import json, os
from common import CFG, ROOT, ledger_rsa, targz

TEXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "text")


def build():
    p, q = ledger_rsa()
    sdir = os.path.join(ROOT, "container", "oldjoe", "build")
    os.makedirs(sdir, exist_ok=True)
    with open(os.path.join(sdir, "secrets.json"), "w") as f:
        json.dump({"p": p, "q": q}, f)
    files = [("shop/README.txt", open(os.path.join(TEXT, "stage3_README.txt"), "rb").read()),
             ("shop/oldjoe_client.py", open(os.path.join(TEXT, "oldjoe_client.py"), "rb").read())]
    out = os.path.join(ROOT, "challenges", "stage3_shop.tar.gz")
    return out, targz(out, files), {"N_bits": (p * q).bit_length()}


if __name__ == "__main__":
    print(build())
