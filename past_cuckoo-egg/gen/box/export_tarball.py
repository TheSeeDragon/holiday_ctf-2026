#!/usr/bin/env python3
"""Export the stage 4 disks as the fallback download.

Usage: export_tarball.py WORK OUT.tar.gz

Boots cornhill single user with ludgate attached, and has the guest's own
tar write both hosts' root and /usr filesystems to a scratch tape. The host
unpacks the tape records back into a tar stream, so owners, modes (setuid
included) and 1987 mtimes are exactly what the guest has. The result holds
cornhill/ and ludgate/ at the top.
"""
import gzip
import io
import os
import struct
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import simbox  # noqa: E402


def tape_records(path):
    """Yield the data records of a SIMH .tap file, stopping at a tape mark."""
    with open(path, "rb") as f:
        while True:
            h = f.read(4)
            if len(h) < 4:
                return
            n = struct.unpack("<I", h)[0]
            if n == 0 or n == 0xFFFFFFFF:
                return
            n &= 0x00FFFFFF
            data = f.read(n + (n & 1))
            f.read(4)
            yield data[:n]


def guest_tar(work, tap):
    disks = [("cornhill.disk", False), ("ludgate.disk", True)]
    text = simbox.ini(disks)
    text = text.replace("set tu dis", f"set tu0 te16\natt tu0 {tap}")
    if os.path.exists(os.path.join(work, tap)):
        os.remove(os.path.join(work, tap))
    v = simbox.start(work, "export", text, timeout=1800)
    simbox.boot(v)
    v.sh("fsck -p /dev/rra0a /dev/rra0h >/dev/null")
    v.sh("mount /dev/ra0h /usr; mount -r /dev/ra1a /mnt/ludgate; "
         "mount -r /dev/ra1h /mnt/ludgate/usr")
    # One tar of everything, rooted so cornhill/ and ludgate/ sit side by side.
    v.sh("rm -f /cornhill /ludgate; ln -s / /cornhill; ln -s /mnt/ludgate /ludgate")
    # The tty line holds 256 characters, so build the list in the guest.
    v.sh("cd /; for h in cornhill ludgate; do echo $h/bin $h/etc $h/lib $h/vmunix; "
         "done > /tmp/l")
    v.sh("for h in cornhill ludgate; do echo $h/usr/adm $h/usr/bin $h/usr/lib; "
         "echo $h/usr/spool $h/usr/u $h/usr/ucb; done >> /tmp/l")
    out = v.sh("cd /; tar cbf 20 /dev/rmt12 `cat /tmp/l` 2>&1", timeout=1800)
    v.sh("rm -f /cornhill /ludgate")
    simbox.halt(v)
    return out


def main():
    work, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    msg = guest_tar(work, "export.tap")
    if msg.strip():
        print("guest tar said:\n" + msg[-1500:])
    raw = b"".join(tape_records(os.path.join(work, "export.tap")))
    # Re-pack: the guest's tar follows symlinks it was given, so check the
    # members and keep the guest's metadata, with gzip at a fixed mtime.
    src = tarfile.open(fileobj=io.BytesIO(raw), mode="r:")
    n = 0
    with open(out, "wb") as f, gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as gz, \
            tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as dst:
        for m in src:
            if not (m.name.startswith("cornhill/") or m.name.startswith("ludgate/")):
                continue
            m.uname = m.gname = ""
            dst.addfile(m, src.extractfile(m) if m.isfile() else None)
            n += 1
    print(f"wrote {out}: {n} members, {os.path.getsize(out) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
