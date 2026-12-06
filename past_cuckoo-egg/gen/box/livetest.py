#!/usr/bin/env python3
"""Boot cornhill with ludgate read-only, log in over a DZ line, run commands.

Usage: livetest.py WORK PORT USER PASSWORD CMD [CMD ...]
"""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import simbox  # noqa: E402
from dzlogin import DZ  # noqa: E402


def boot_box(work, port, name="live"):
    text = simbox.ini([("cornhill.disk", False), ("ludgate.disk", True)],
                      dz_port=port)
    v = simbox.start(work, name, text, timeout=180)
    simbox.boot(v)
    simbox.multiuser(v)
    # Keep reading the console so the simulator never blocks on output.
    threading.Thread(target=lambda: v.p.expect(["@@never@@"], timeout=86400),
                     daemon=True).start()
    return v


def wait_login(port, limit=120):
    t0 = time.time()
    while time.time() - t0 < limit:
        try:
            d = DZ(port, timeout=3)
            d.send("")
            d.expect("login:", 3)
            d.timeout = 60
            return d, time.time() - t0
        except Exception:
            time.sleep(0.5)
    raise SystemExit("no login prompt")


def main():
    work, port, user, pw = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    v = boot_box(work, port)
    d, secs = wait_login(port)
    print(f"[login prompt after {secs:.1f}s]")
    d.login(user, pw)
    for c in sys.argv[5:]:
        print(f"% {c}")
        print(d.run(c, 120))
    v.p.kill(9)


if __name__ == "__main__":
    main()
