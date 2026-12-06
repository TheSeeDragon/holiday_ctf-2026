#!/usr/bin/env python3
"""Build the stage 4 disk images in SIMH.

Usage: build_disks.py DIST WORK [STAGE4]

  DIST    folder with the 4.3BSD distribution files from TUHS, unzipped:
          stand, miniroot, rootdump, usr.tar
  WORK    scratch folder. Keeps base.disk (stock 4.3BSD) between runs.
  STAGE4  output of gen/stage4.py (default challenges/stage4)

Writes WORK/cornhill.disk and WORK/ludgate.disk. Needs the patched SIMH
from build_simh.sh on PATH as vax780, or named in $VAX780.
"""
import os
import re
import subprocess
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import simbox  # noqa: E402
from mktap import write_file  # noqa: E402

# Messages that mean a replay step failed.
ERRORS = re.compile(r"not found|No such file|cannot|Can't|can't|Permission denied|"
                    r"kpatch: (?!patched)|Usage|usage:|illegal|Bad |File exists", re.I)


def stand_files(dist, work):
    """Pull boot and copy out of the tp archive on the stand tape file.

    The tp directory sits at 512-byte block 8. tapea counts from block 7,
    and the programs are headerless: load at 0, start at 2."""
    d = open(os.path.join(dist, "stand"), "rb").read()
    for i in range(4096, 4096 + 64 * 62, 64):
        e = d[i:i + 64]
        name = e[:32].split(b"\0")[0].decode("latin-1")
        if name not in ("boot", "copy"):
            continue
        _mode, _u, _g, _sp, s0, s1, _t, tapea = struct.unpack("<HBBBBHIH", e[32:46])
        size = (s0 << 16) | s1
        with open(os.path.join(work, name), "wb") as f:
            f.write(d[(tapea + 7) * 512:(tapea + 7) * 512 + size])


def dist_tape(dist, work):
    tap = os.path.join(work, "43bsd.tap")
    with open(tap, "wb") as out:
        for name, rec in [("stand", 512), ("miniroot", 10240),
                          ("rootdump", 10240), ("usr.tar", 10240)]:
            write_file(out, os.path.join(dist, name), rec)
        out.write(struct.pack("<I", 0))
    return tap


def build_base(dist, work):
    """Stock 4.3BSD on an RA81: root on ra0a, /usr on ra0h."""
    stand_files(dist, work)
    dist_tape(dist, work)
    disk = os.path.join(work, "base.disk")
    if os.path.exists(disk):
        os.remove(disk)
    disks = [("base.disk", False)]

    # 1. standalone copy: miniroot from tape file 1 into the swap partition.
    text = simbox.ini(disks, "43bsd.tap", idle=False).replace("load boot 0", "load copy 0")
    v = simbox.start(work, "base1", text)
    v.expect("From:")
    v.send("ht(8,1)")   # TM03 on the second massbus adapter
    v.expect("To:")
    v.send("ra(0,1)")
    v.expect("Copy completed")
    v.expect("sim>")
    v.send("q")

    # 2. miniroot: restore the root dump onto ra0a with the xtr script.
    v = simbox.start(work, "base2", simbox.ini(disks, "43bsd.tap", idle=False))
    simbox.boot(v, "ra(0,1)vmunix", "ra0*")   # * = root on the swap partition
    v.sh("cd /; disk=ra0 type=ra81 tape=ht sh xtr", timeout=1800)
    simbox.halt(v)

    # 3. new root: /usr on ra0h from usr.tar, devices, fstab.
    v = simbox.start(work, "base3", simbox.ini(disks, "43bsd.tap", idle=False))
    simbox.boot(v)
    v.sh("date 8711160930")
    v.sh("cd /dev; sh MAKEDEV ht0 dz0 pty0; cd /")
    v.sh("echo /dev/ra0a:/:rw:1:1 > /etc/fstab; echo /dev/ra0h:/usr:rw:1:2 >> /etc/fstab")
    v.sh("newfs ra0h ra81", timeout=1800)
    v.sh("mount /dev/ra0h /usr")
    v.sh("cd /usr; mt -f /dev/rmt12 rew; mt -f /dev/rmt12 fsf 3")
    v.sh("cd /usr; tar xpbf 20 /dev/rmt12", timeout=3600)
    v.sh("cd /; umount /dev/ra0h; fsck /dev/rra0h", timeout=1800)
    for line in ("ifconfig imp0", "ifconfig en0", "^hostid", "route add"):
        v.sh(f"sed -e '/{line}/d' /etc/rc.local > /tmp/r; cp /tmp/r /etc/rc.local")
    simbox.halt(v)
    print("base install done")


def build_host(work, stage4, host):
    disk = f"{host}.disk"
    path = os.path.join(work, disk)
    subprocess.run(["cp", "--sparse=always", os.path.join(work, "base.disk"), path],
                   check=True)
    simbox.tape_from_tar(os.path.join(stage4, host, "stage.tar"),
                         os.path.join(work, f"{host}.tap"))
    v = simbox.start(work, f"{host}_build",
                     simbox.ini([(disk, False)], f"{host}.tap"), timeout=1800)
    simbox.boot(v)
    v.sh("fsck -p /dev/rra0a /dev/rra0h", timeout=600)
    v.sh("mount /dev/ra0h /usr")
    v.sh("mkdir /usr/tmp/s; cd /usr/tmp/s; mt -f /dev/rmt12 rew; "
         "tar xpbf 20 /dev/rmt12; cd /", timeout=600)
    out = v.sh("sh /usr/tmp/s/prep.sh 2>&1", timeout=600)
    simbox.halt(v)
    # Second boot, on the patched kernel, for the timeline.
    v = simbox.start(work, f"{host}_replay",
                     simbox.ini([(disk, False)]), timeout=1800)
    simbox.boot(v)
    v.sh("fsck -p /dev/rra0a /dev/rra0h", timeout=600)
    v.sh("mount /dev/ra0h /usr")
    out += v.sh("sh /usr/tmp/s/replay.sh 2>&1", timeout=3600)
    simbox.halt(v)
    if "PREP-DONE" not in out or "kpatch: patched" not in out:
        print(out[-2000:])
        raise SystemExit(f"{host}: prep failed")
    bad = [l for l in out.splitlines() if ERRORS.search(l)]
    if bad or "REPLAY-DONE" not in out:
        print(f"{host}: replay problems:")
        print("\n".join(bad[:40]) or out[-2000:])
        raise SystemExit(1)
    print(f"{host}: built {path}")


def main():
    dist = os.path.abspath(sys.argv[1])
    work = os.path.abspath(sys.argv[2])
    stage4 = os.path.abspath(sys.argv[3] if len(sys.argv) > 3 else
                             os.path.join(HERE, "..", "..", "challenges", "stage4"))
    os.makedirs(work, exist_ok=True)
    if not os.path.exists(os.path.join(work, "base.disk")):
        build_base(dist, work)
    for host in ("cornhill", "ludgate"):
        build_host(work, stage4, host)


if __name__ == "__main__":
    main()
