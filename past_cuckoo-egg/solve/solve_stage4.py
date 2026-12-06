#!/usr/bin/env python3
"""Reference solve for stage 4. Usage: solve_stage4.py [stage4_nest.tar.gz]

Defaults to ../challenges/stage4_nest.tar.gz, the fallback download that
gen/box/export_tarball.py writes from the live disks. On the live box the
same steps work with awk, find, ls and cat (see the README).

  a  a second uid 0 account in ludgate's passwd that wtmp never shows
  b  setuid root files on ludgate that cornhill does not have
  c  a script in a ~/bin that logs passwords, and the log it writes
"""
import os
import re
import stat
import struct
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    HERE, "..", "challenges", "stage4_nest.tar.gz")
t = tarfile.open(path)
members = {m.name: m for m in t.getmembers()}


def read(name):
    return t.extractfile(members[name]).read().decode("latin-1")


# a: uid 0 accounts other than root, and whether wtmp ever saw them.
wtmp = t.extractfile(members["ludgate/usr/adm/wtmp"]).read()
names = {wtmp[i + 8:i + 16].rstrip(b"\0").decode() for i in range(0, len(wtmp), 36)}
dormant = [l.split(":")[0] for l in read("ludgate/etc/passwd").splitlines()
           if l.split(":")[2] == "0" and l.split(":")[0] != "root"]
for d in dormant:
    print(f"a: uid 0 account {d}, logins in wtmp: {'yes' if d in names else 'none'}")
a = [d for d in dormant if d not in names][0]

# b: setuid root on ludgate only.
def suid(host):
    return {n[len(host) + 1:] for n, m in members.items()
            if n.startswith(host + "/") and m.isfile() and m.uid == 0
            and m.mode & stat.S_ISUID}
extra = sorted(suid("ludgate") - suid("cornhill"))
print("b: setuid root on ludgate only:", extra)
b = "/" + extra[0]

# c: scripts in home bin dirs that append a password to a log.
c = None
for n, m in members.items():
    if re.match(r"cornhill/usr/u/[^/]+/bin/", n) and m.isfile():
        body = read(n)
        if "stty -echo" in body and ">>" in body:
            log = re.search(r">>\s*(\S+)", body).group(1)
            line = read("cornhill" + log).split("\n")[0]
            print(f"c: trojan {n}, log {log}: {line}")
            c = line.split()[1]

print(f"Flag{{{a}-{b}-{c}}}")
