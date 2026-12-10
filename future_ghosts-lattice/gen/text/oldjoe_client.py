#!/usr/bin/env python3
"""Minimal client for Old Joe's shop.

Usage: python3 oldjoe_client.py HOST PORT N A [A ...]
Tunes the machine to N, runs period finding once for each base A, and
prints one reading per line as "a y". N and A take decimal or 0x hex.
"""
import socket, sys


def main():
    if len(sys.argv) < 5:
        sys.exit(__doc__)
    host, port, n, bases = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:]
    with socket.create_connection((host, port), timeout=30) as s:
        f = s.makefile("rw", newline="\n")

        def prompt():
            buf = ""
            while not buf.endswith("\n> "):
                ch = f.read(1)
                if not ch:
                    break
                buf += ch
            return buf[:-3].strip()

        def ask(line):
            f.write(line + "\n"); f.flush()
            return prompt()

        prompt()  # skip the banner
        print(ask("N " + n), file=sys.stderr)
        for a in bases:
            reply = ask("a " + a)
            if "reading y = " in reply:
                print(a, reply.split("reading y = ")[1])
            else:
                print(reply, file=sys.stderr)
        ask("quit")


if __name__ == "__main__":
    main()
