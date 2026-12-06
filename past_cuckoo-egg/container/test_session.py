#!/usr/bin/env python3
"""Play one player session through cuckoo-run and solve stage 4 by hand.

Usage: test_session.py [command to start a session]
Default: sh container/cuckoo-run (needs docker and the cuckoo-box image).
"""
import re
import sys
import time

import pexpect

cmd = sys.argv[1] if len(sys.argv) > 1 else "sh container/cuckoo-run"
t0 = time.time()
p = pexpect.spawn(cmd, encoding="latin-1", timeout=90, dimensions=(24, 80))
p.logfile_read = open("/tmp/session.log", "w")
p.expect("login: ")
print(f"login prompt after {time.time() - t0:.1f}s")
p.sendline("cratchit")
p.expect("Password:")
p.sendline("humbug")
p.expect("% ")
p.sendline("set prompt='@@ '")
p.expect("@@ ")
p.expect("@@ ")

def run(c):
    p.sendline(c)
    p.expect("@@ ", timeout=60)
    return p.before.split("\r\n", 1)[1] if "\r\n" in p.before else p.before

uid0 = run("awk -F: '$3 == 0 && $1 != \"root\" {print $1}' /mnt/ludgate/etc/passwd").split()
print("4a uid 0 accounts:", uid0)
print("   in ludgate wtmp:", run(f"grep -c {uid0[0]} /mnt/ludgate/usr/adm/wtmp").strip())
corn = set(run("find / -xdev -perm -4000 -user root -print; find /usr -xdev -perm -4000 -user root -print").split())
lud = set(run("find /mnt/ludgate /mnt/ludgate/usr -xdev -perm -4000 -user root -print").split())
extra = sorted(x.replace("/mnt/ludgate", "") or "/" for x in lud
               if x.replace("/mnt/ludgate", "") not in corn)
print("4b setuid root on ludgate only:", extra)
print("   file:", run(f"file /mnt/ludgate{extra[0]}").strip())
ls = run("ls -la ~/bin")
print("4c ~cratchit/bin:\n" + ls)
log = re.search(r">> (\S+)", run("cat ~/bin/.su")).group(1)
line = run(f"cat {log}").strip()
print("   log", log, ":", line)
pw = line.split()[1]
flag = f"Flag{{{uid0[0]}-{extra[0]}-{pw}}}"
print(flag)
# Isolation checks from inside the guest.
print("guest root via .x:", run("/usr/lib/uucp/.x -c 'id' </dev/null").strip())
p.sendline("logout")
p.expect("login: ", timeout=30)   # a real terminal: getty asks again
p.close(force=True)
print(f"session ended, total {time.time() - t0:.1f}s")
