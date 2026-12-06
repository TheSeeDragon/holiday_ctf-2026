"""Binary records in the 4.3BSD VAX formats (little-endian, 32-bit long).

  wtmp / utmp   struct utmp    { char line[8]; char name[8]; char host[16]; long time; }
  lastlog       struct lastlog { long time; char line[8]; char host[16]; }  indexed by uid
  acct          struct acct    { char comm[10]; comp_t utime, stime, etime;
                                 long btime; u_short uid, gid; short mem;
                                 comp_t io; dev_t tty; char flag; }  32 bytes

Times are seconds since 1970 in GMT. comp_t is the kernel's 3-bit base-8
exponent and 13-bit fraction, in 1/64 second units (AHZ).
"""
import calendar
import struct

AHZ = 64
NODEV = 0xFFFF
AFORK, ASU = 0o1, 0o2

# 4.3BSD VAX character device majors, as the guest's /dev shows them.
CONSOLE_DEV = (0 << 8) | 0
DZ_MAJOR = 1
PTY_MAJOR = 20


def unix_time(when):
    """datetime (naive, GMT) to time_t."""
    return calendar.timegm(when.timetuple())


def _pad(s, n):
    b = s.encode("ascii")
    assert len(b) <= n, (s, n)
    return b + b"\0" * (n - len(b))


def utmp(line, name, host, when):
    return _pad(line, 8) + _pad(name, 8) + _pad(host, 16) + \
        struct.pack("<l", unix_time(when))


def lastlog_file(entries):
    """entries: {uid: (when, line, host)}. Returns the whole sparse-style file."""
    if not entries:
        return b""
    size = (max(entries) + 1) * 28
    buf = bytearray(size)
    for uid, (when, line, host) in entries.items():
        rec = struct.pack("<l", unix_time(when)) + _pad(line, 8) + _pad(host, 16)
        buf[uid * 28:uid * 28 + 28] = rec
    return bytes(buf)


def comp_t(ticks):
    """Encode a count of 1/64 s ticks the way kern_acct.c compress() does."""
    t, exp, rnd = int(ticks), 0, 0
    while t >= 8192:
        exp += 1
        rnd = t & 0o4
        t >>= 3
    if rnd:
        t += 1
        if t >= 8192:
            t >>= 3
            exp += 1
    return (exp << 13) + t


def tty_dev(tty):
    """tty name to dev_t: tty00.. on the DZ11s, ttyp0.. on ptys, NODEV else."""
    if tty in (None, "__", "?"):
        return NODEV
    if tty == "console":
        return CONSOLE_DEV
    if tty.startswith("ttyp"):
        return (PTY_MAJOR << 8) | int(tty[4:], 16)
    if tty.startswith("tty"):
        return (DZ_MAJOR << 8) | int(tty[3:])
    raise ValueError(tty)


def acct(comm, user_s, sys_s, elapsed_s, when, uid, gid, tty, flag, mem=0, io=0):
    return struct.pack(
        "<10sHHHlHHhHHB", _pad(comm[:10], 10),
        comp_t(round(user_s * AHZ)), comp_t(round(sys_s * AHZ)),
        comp_t(round(elapsed_s * AHZ)), unix_time(when),
        uid, gid, mem, comp_t(io), tty_dev(tty), flag) + b"\0"


assert len(acct("x", 0, 0, 0, __import__("datetime").datetime(1987, 1, 1),
                0, 0, None, 0)) == 32
