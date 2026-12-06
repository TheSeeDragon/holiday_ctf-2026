#!/usr/bin/env python3
"""Reference solve for stage 5. Usage: solve_stage5.py [stage5 dir]

Defaults to ../challenges/stage5.

1. Take the intruder's sessions (GMT) from the memo.
2. Find each one in ludgate's call log: it came from the international
   gateway, and the last four digits name the gateway port.
3. Find the same call in NORDGATE's records (Copenhagen, GMT+1) by port,
   destination and time. That gives the foreign PAD.
4. In the toll records (Finland, GMT+2) find who was on the line to that
   PAD for the whole of every session. The exchange clock gains, so try
   offsets until exactly one number fits all six.
"""
import datetime as dt
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "challenges", "stage5")
CARRIER_GMT = dt.timedelta(hours=1)   # Copenhagen, winter
TOLL_GMT = dt.timedelta(hours=2)      # Finland, winter

P = lambda s: dt.datetime.strptime(s.title(), "%d-%b-%y %H:%M:%S")  # noqa: E731

# 1. sessions from the memo: "host line Day DD Mon HH:MM - HH:MM"
sessions = []
for m in re.finditer(r"^\s+(\S+)\s+(tty\d+)\s+\w+ (\d+ \w+) (\d\d:\d\d) - (\d\d:\d\d)",
                     open(os.path.join(d, "README.txt")).read(), re.M):
    on = dt.datetime.strptime(f"{m[3]} 1987 {m[4]}", "%d %b %Y %H:%M")
    off = dt.datetime.strptime(f"{m[3]} 1987 {m[5]}", "%d %b %Y %H:%M")
    if off < on:
        off += dt.timedelta(days=1)
    sessions.append((m[1], m[2], on, off))
print(f"{len(sessions)} sessions from the memo")

# 2. ludgate's log
lud = []
for line in open(os.path.join(d, "ludgate_calls.log")):
    m = re.match(r"(\S+ \S+)\s+(\S+ \S+)\s+(\d{4} \d{4})\s+(\S+)", line)
    if m:
        lud.append((P(m[1]), P(m[2]), m[3], m[4]))
calls = []
for host, tty, on, off in sessions:
    want = "tty07" if host == "cornhill" else tty
    c = [x for x in lud if x[3] == want and abs(x[0] - on) < dt.timedelta(minutes=1)]
    assert len(c) == 1, (host, on, c)
    calls.append(c[0])
    print(f"  {on:%d %b %H:%M} GMT  ludgate {c[0][0]:%H:%M:%S}-{c[0][1]:%H:%M:%S}  from {c[0][2]}")

# 3. NORDGATE's records
car = []
for line in open(os.path.join(d, "nordgate_calls.txt")):
    m = re.match(r"N\d+\s+(\S+ \S+)\s+(\S+ \S+)\s+(.+?)\s{2,}TID (\d{4} \d{4})\s+(\d\d)$", line)
    if m:
        car.append((P(m[1]) - CARRIER_GMT, P(m[2]) - CARRIER_GMT, m[3], m[4], int(m[5])))
lud_addr = re.search(r"ADDRESS (\d{4} \d{4})", open(os.path.join(d, "ludgate_calls.log")).read())[1]
legs = []
for con, clr, calling, _line in calls:
    port = int(calling.split()[1])
    c = [x for x in car if x[3] == lud_addr and x[4] == port
         and abs(x[0] - con) < dt.timedelta(minutes=1)]
    assert len(c) == 1, (con, c)
    legs.append(c[0])
    print(f"  NORDGATE {c[0][0]:%d %b %H:%M:%S} GMT  {c[0][2]}")
pads = {re.search(r"PAD (\S+)", x[2])[1] for x in legs}
assert len(pads) == 1, pads
pad = pads.pop()

# 4. toll records for that PAD's access number
toll_text = open(os.path.join(d, "toll_records.txt")).read()
dialin = re.search(r"(\d+ \d+)\s+PAD " + re.escape(pad), toll_text)[1]
toll = []
for line in toll_text.splitlines():
    m = re.match(r"(\d\d-\d\d-\d\d) (\d\d:\d\d:\d\d) (\d+ \d+)\s+(\d+ \d+)\s+(\d+):(\d\d)$", line)
    if m and m[4] == dialin:
        t = dt.datetime.strptime(f"{m[1]} {m[2]}", "%d-%m-%y %H:%M:%S") - TOLL_GMT
        toll.append((t, t + dt.timedelta(minutes=int(m[5]), seconds=int(m[6])), m[3]))


def fits(offset):
    """Numbers whose calls cover every leg when printed times run `offset` fast."""
    score = {}
    for a, b, _o, _d, _p in legs:
        for s, e, num in toll:
            if s - offset <= a and e - offset >= b:
                score.setdefault(num, set()).add(a)
    return score


naive = fits(dt.timedelta(0))
best = max(naive.items(), key=lambda kv: len(kv[1]), default=(None, set()))
print(f"  clock taken as right: best is {best[0]} with {len(best[1])} of {len(legs)}")
assert len(best[1]) < len(legs), "naive reading should not solve it"
found = {}
for sec in range(0, 901, 5):
    for num, hit in fits(dt.timedelta(seconds=sec)).items():
        if len(hit) == len(legs):
            found.setdefault(num, []).append(sec)
assert len(found) == 1, found
num, secs = found.popitem()
print(f"  exchange clock {min(secs)}-{max(secs)} s fast: {num} covers all {len(legs)}")
for line in open(os.path.join(d, "directory.txt")):
    if line.startswith(num):
        town = line.split()[-1]
        print("  " + line.rstrip())
print(f"Flag{{{town}-{num.replace(' ', '')}}}")
