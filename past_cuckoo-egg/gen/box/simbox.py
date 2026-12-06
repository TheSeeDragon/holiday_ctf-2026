"""Drive SIMH vax780 running 4.3BSD: write ini files, boot, run shell commands.

The 4.3BSD standalone boot ignores the flags in R11 and always asks for the
kernel name and the root device, then stops in single user mode. boot()
answers those prompts. multiuser() sends ^D to carry on to multi-user.
"""
import os
import struct

import pexpect

from vax import Vax

DEVICES_OFF = ["cr", "lpt", "rl", "hk", "ry", "ts", "tq"]


def ini(disks, tape=None, dz_port=None, dz_lines=8, idle=True, extra=""):
    """disks: list of (path, readonly). Returns ini text that boots ra0."""
    out = ["set cpu 8m"]
    if idle:
        # 4.3BSD idle detection lives in our SIMH patch, keyed on IPL 0.
        out += ["set cpu idle", "dep cpu idle_ipl 1"]
    out.append("set tto 7b")
    out += [f"set {d} dis" for d in DEVICES_OFF]
    for i, (path, ro) in enumerate(disks):
        out.append(f"set rq{i} ra81")
        out.append(f"att {'-r ' if ro else ''}rq{i} {path}")
    if tape:
        out += ["set tu0 te16", f"att tu0 {tape}"]
    else:
        out.append("set tu dis")
    if dz_port:
        out += [f"set dz lines={dz_lines}", f"att dz {dz_port}"]
    out.append(extra)
    out += ["load boot 0", "d r10 9", "d r11 3", "run 2"]
    return "\n".join(x for x in out if x) + "\n"


def start(work, name, text, log=None, timeout=600):
    path = os.path.join(work, name + ".ini")
    with open(path, "w") as f:
        f.write(text)
    if log is None:
        log = open(os.path.join(work, name + ".log"), "w")
    return Vax(path, work, log=log, timeout=timeout)


def boot(v, kernel="ra(0,0)vmunix", root="ra0"):
    v.expect("Boot")
    v.expect(":")
    v.send(kernel)
    v.expect(r"root device\? ")
    v.send(root)
    v.expect("# ")


def multiuser(v):
    v.p.sendcontrol("d")


def halt(v):
    """Sync and stop the simulator. 4.3BSD keeps no clean flag, and the
    next boot runs fsck anyway."""
    try:
        v.sh("sync; sync; sync", timeout=60)
    except pexpect.TIMEOUT:
        pass
    v.p.sendcontrol("e")
    v.expect("sim>")
    v.send("q")
    v.p.expect(pexpect.EOF)


def tape_from_tar(tar_path, tap_path, recsize=10240):
    """One tar file on a SIMH tape, in 10240-byte records (tar b 20)."""
    data = open(tar_path, "rb").read()
    with open(tap_path, "wb") as out:
        for off in range(0, len(data), recsize):
            rec = data[off:off + recsize].ljust(recsize, b"\0")
            hdr = struct.pack("<I", recsize)
            out.write(hdr + rec + hdr)
        out.write(struct.pack("<I", 0) * 2)
