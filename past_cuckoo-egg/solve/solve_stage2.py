#!/usr/bin/env python3
"""Reference solve for stage 2. Usage: solve_stage2.py [captures dir]

Defaults to ../challenges/stage2/captures.

Applies the tty line discipline: BS erases one char, ^U kills the line,
XON/XOFF and high-bit noise are dropped. Then finds the command that moves
a file into a system directory.
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CAPS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    HERE, "..", "challenges", "stage2", "captures")


def clean(raw):
    lines, cur = [], []
    for b in raw:
        if b in (0x11, 0x13, 0x0d) or b >= 0x80:
            continue
        if b == 0x08:
            if cur:
                cur.pop()
        elif b == 0x15:
            cur = []
        elif b == 0x0a:
            lines.append("".join(cur))
            cur = []
        else:
            cur.append(chr(b))
    return lines


# A prompt, a command, a local file, then an absolute path in a system dir.
MOVE = re.compile(r"^(?:% )?(\S+) (\.\S+) (/(?:usr/)?(?:lib|etc|bin)/\S+)$")

for path in sorted(glob.glob(os.path.join(CAPS, "*.cap"))):
    for line in clean(open(path, "rb").read()):
        m = MOVE.match(line)
        if m:
            print(path, "|", line)
            print(f"Flag{{{m.group(3)}}}")
