"""Stage 5, The gravestone. Strongroom S2 vault firmware signed with LMS. After
a failed patch on 19 Nov 2034 the signing VM was restored from a snapshot and
set to non-persistent, so every reboot rolled the leaf counter back to 18.
Leaf 18 signs four different images, which is enough to forge a fifth."""
import hashlib, json, math, os, sys
from common import CFG, DRBG, ROOT, targz
from lms_sign import LMSKey
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "text"))
import lms_verify as lv

TEXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "text")

# (date, version, leaf, boot) in signing order
PRE = [("2033-%02d-%02d" % (6 + i, 14) if 6 + i <= 12 else "2034-%02d-14" % (i - 6), "6.%d.0" % i, i, 0)
       for i in range(18)]
POST = [("2034-12-09", "7.0.0", 18, 1), ("2034-12-16", "7.0.1", 19, 1),
        ("2035-01-20", "7.1.0", 18, 2),
        ("2035-03-10", "7.2.0", 18, 3), ("2035-03-24", "7.2.1", 19, 3), ("2035-04-07", "7.2.2", 20, 3),
        ("2035-06-16", "7.3.0", 18, 4)]
NOTES = ["Fix door sensor debounce", "Audit log rotation", "Time lock: daylight saving", "Faster PIN pad",
         "Alarm relay watchdog", "Security fixes", "Strongroom S2 rev B boards", "Dual-control mode"]


def firmware(rng, date, version):
    payload = rng.bytes(4096)
    head = (f"SMVAULT-FW 1\nmodel: Strongroom S2\nvendor: Scrooge & Marley Facilities\nversion: {version}\n"
            f"date: {date}\nnotes: {rng.choice(NOTES)}\nsize: {len(payload)}\n"
            f"sha256: {hashlib.sha256(payload).hexdigest()}\n---\n").encode()
    return head + payload


def forge_cost_bits(key, sigs_msgs, q):
    """Exact expected log2 tries to forge at leaf q. A dynamic program over the
    checksum: message digits are uniform, each must be at or above its minimum,
    and the three checksum digits must be too."""
    mins = [16] * lv.P
    for msg, sig in sigs_msgs:
        C = sig[8:40]
        for i, d in enumerate(lv.digits(key.I, q, C, msg)):
            mins[i] = min(mins[i], d)
    dist = {0: 1.0}                       # sum of (15 - digit) -> probability
    for m in mins[:64]:
        nd = {}
        for s, p in dist.items():
            for d in range(m, 16):
                nd[s + 15 - d] = nd.get(s + 15 - d, 0.0) + p / 16
        dist = nd
    total = 0.0
    for s, p in dist.items():
        ck = (s << 4).to_bytes(2, "big")
        cd = [ck[0] >> 4, ck[0] & 15, ck[1] >> 4]
        if all(x >= m for x, m in zip(cd, mins[64:])):
            total += p
    return -math.log2(total)


def build():
    for attempt in range(100):
        rng = DRBG(f"stage5/{attempt}")
        key = LMSKey(rng.bytes(16), rng.bytes(32))
        rel = []
        for date, ver, q, boot in PRE + POST:
            fw = firmware(rng, date, ver)
            sig = key.sign(q, fw, rng.bytes(32))
            assert lv.verify(key.pub, fw, sig)
            rel.append((date, ver, q, boot, fw, sig))
        cost = forge_cost_bits(key, [(r[4], r[5]) for r in rel if r[2] == 18], 18)
        if 18.5 <= cost <= 20.0:
            break
    else:
        raise RuntimeError("no suitable key")

    files, log = [], []
    for date, ver, q, boot, fw, sig in rel:
        name = f"strongroom-s2_{ver}"
        files += [(f"gravestone/firmware/{name}.fw", fw), (f"gravestone/firmware/{name}.sig", sig)]
    boots_seen = set()
    for date, ver, q, boot, fw, sig in rel:
        if boot and boot not in boots_seen:
            boots_seen.add(boot)
            log.append(f"{date} 08:02:11 vault-sign systemd[1]: Started vault-sign signing service.")
            log.append(f"{date} 08:02:12 vault-sign signer[611]: lms: state loaded from /var/lib/signer/lms.state, next leaf 18 of 32")
        log.append(f"{date} 10:{15 + q % 40:02d}:07 vault-sign signer[611]: signed strongroom-s2_{ver}.fw sha256={hashlib.sha256(fw).hexdigest()[:16]}... leaf {q}")
        if q == 17:
            log.append("2034-11-18 17:40:00 vault-sign vmware-tools[402]: snapshot 'pre-patch 2034-11-18' taken")
            log.append("2034-11-19 09:13:55 vault-sign kernel: EXT4-fs error (device sda1): ext4_lookup:1601: inode #2: comm signer: deleted inode referenced")
            log.append("2034-11-19 11:30:12 vault-sign vmware-tools[402]: reverted to snapshot 'pre-patch 2034-11-18'")
            log.append("2034-11-19 11:31:40 vault-sign vmware-tools[402]: disk mode set to independent-nonpersistent")
    rd = lambda n: open(os.path.join(TEXT, n), "rb").read()
    files = [("gravestone/README.txt", rd("stage5_README.txt")),
             ("gravestone/keys/strongroom-signing.pub", key.pub),
             ("gravestone/tools/lms_verify.py", rd("lms_verify.py")),
             ("gravestone/tools/strongroom_push.py", rd("strongroom_push.py")),
             ("gravestone/ops/ticket-SM-5120.txt", rd("stage5_ticket.txt")),
             ("gravestone/ops/vault-sign.log", ("\n".join(log) + "\n").encode())] + files
    out = os.path.join(ROOT, "challenges", "stage5_gravestone.tar.gz")
    h = targz(out, files)

    sdir = os.path.join(ROOT, "container", "strongroom", "build")
    os.makedirs(sdir, exist_ok=True)
    with open(os.path.join(sdir, "lms_verify.py"), "wb") as f:
        f.write(rd("lms_verify.py"))
    json.dump({"pub": key.pub.hex(), "known": sorted(hashlib.sha256(r[4]).hexdigest() for r in rel),
               "latest": "7.3.0", "flag": CFG["stage5"]["flag"]}, open(os.path.join(sdir, "strongroom.json"), "w"), indent=1)
    return out, h, {"attempt": attempt, "cost_bits": round(cost, 1)}


if __name__ == "__main__":
    print(build())
