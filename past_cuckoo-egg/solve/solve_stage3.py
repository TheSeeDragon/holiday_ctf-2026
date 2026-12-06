#!/usr/bin/env python3
"""Reference solve for stage 3. Usage: solve_stage3.py [stage3 dir]

Defaults to ../challenges/stage3. Runs the wordlist against the DES crypt
hashes the way John would, using passlib so it works without John installed.
    pip install --break-system-packages passlib
"""
import os
import sys

from passlib.hash import des_crypt

HERE = os.path.dirname(os.path.abspath(__file__))
d = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    HERE, "..", "challenges", "stage3")

TARGET = "cratchit"

hashes = {}
for line in open(os.path.join(d, "passwd")):
    parts = line.rstrip("\n").split(":")
    if len(parts) >= 2 and parts[1] and parts[1] != "*":
        hashes[parts[0]] = parts[1]

words = [w.strip() for w in open(os.path.join(d, "wordlist.txt")) if w.strip()]

cracked = {}
for login, h in hashes.items():
    for w in words:
        if des_crypt.verify(w, h):
            cracked[login] = w
            break

for login, w in sorted(cracked.items()):
    print(f"cracked  {login:<10} {w}")
print(f"{len(cracked)} of {len(hashes)} hashes cracked")

if TARGET in cracked:
    print(f"Flag{{{cracked[TARGET]}}}")
else:
    print(f"{TARGET} not cracked")
