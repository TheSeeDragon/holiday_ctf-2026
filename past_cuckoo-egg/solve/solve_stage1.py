#!/usr/bin/env python3
"""Reference solve for stage 1. Usage: solve_stage1.py [stage1 dir]

Defaults to ../challenges/stage1."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    HERE, "..", "challenges", "stage1")
SYSTEM = {"root", "daemon", "uucp", "news", "operator"}

usage = {}
for line in open(f"{d}/lastcomm.txt"):
    m = re.match(r"\S+\s+\S+\s+(\S+)\s+\S+\s+([\d.]+) secs", line)
    usage[m.group(1)] = usage.get(m.group(1), 0) + round(float(m.group(2)) * 100)

billed, rate = set(), None
for line in open(f"{d}/ledger.txt"):
    m = re.match(r"RATE \S+ ([\d.]+) PER CPU HOUR", line)
    if m:
        rate = float(m.group(1))
    m = re.match(r"\d{4}\s+(\S+)", line)
    if m:
        billed.add(m.group(1))

cost = lambda h: h / 100 * rate / 3600  # noqa: E731
total = sum(v for u, v in usage.items() if u not in SYSTEM)
print(f"unix billable total: {cost(total):.2f}")
for u, v in usage.items():
    if u not in SYSTEM and u not in billed:
        print(f"unbilled: {u} {v / 100:.2f} s = {cost(v):.2f}")
        print(f"Flag{{{u}_{v / 100:.2f}}}")
