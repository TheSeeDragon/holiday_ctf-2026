#!/usr/bin/env python3
"""Build the Cuckoo's Egg CTFd download bundles.

Usage: python3 gen/build.py [outdir]

Writes into challenges/ by default: stageN/ folders, stageN_*.tar.gz
bundles, SHA256SUMS, and flags.txt (organizers only, never upload it).
"""
import gzip
import hashlib
import os
import sys
import tarfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402
import stage1  # noqa: E402
import stage2  # noqa: E402
import stage3  # noqa: E402
import stage4  # noqa: E402
import stage5  # noqa: E402

STAGES = [
    ("stage1", "stage1_accounting.tar.gz", stage1.build),
    ("stage2", "stage2_printout.tar.gz", stage2.build),
    ("stage3", "stage3_passwd.tar.gz", stage3.build),
    # Stage 4 is a live box, not a download: this writes the inputs for
    # gen/box/build_disks.py. The fallback tarball comes from
    # gen/box/export_tarball.py after the disks are built.
    ("stage4", None, stage4.build),
    ("stage5", "stage5_trace.tar.gz", stage5.build),
]


def tar_dir(src, dest):
    # Fixed mtime and owner so the same config always gives the same bundle.
    def norm(ti):
        ti.mtime, ti.uid, ti.gid, ti.uname, ti.gname = 525916800, 0, 0, "", ""
        ti.mode = 0o644
        return ti
    with open(dest, "wb") as raw, \
            gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz, \
            tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for root, _dirs, files in sorted(os.walk(src)):
            for name in sorted(files):
                p = os.path.join(root, name)
                t.add(p, arcname=os.path.relpath(p, os.path.dirname(src)),
                      filter=norm)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else common.CHALLENGES_DIR
    cfg = common.load_config()
    os.makedirs(out, exist_ok=True)
    flags, sums = [], []
    for name, bundle, fn in STAGES:
        d = os.path.join(out, name)
        flags.append(f"{name}: {fn(cfg, d)}")
        if bundle is None:
            print(f"built {d}/ (disk inputs)")
            continue
        b = os.path.join(out, bundle)
        tar_dir(d, b)
        sums.append(f"{sha256(b)}  {bundle}")
        print(f"built {b} ({os.path.getsize(b) / 1024:.0f} KB)")
    with open(os.path.join(out, "SHA256SUMS"), "w") as f:
        f.write("\n".join(sums) + "\n")
    with open(os.path.join(out, "flags.txt"), "w") as f:
        f.write("\n".join(flags) + "\n")
    print("\n".join(flags))


if __name__ == "__main__":
    main()
