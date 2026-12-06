"""Small pexpect helper to drive a SIMH vax780 console running 4.3BSD."""
import sys
import pexpect

import os
VAX = os.environ.get("VAX780", "vax780")
N = 0


class Vax:
    def __init__(self, ini, cwd, log=sys.stdout, timeout=120):
        self.p = pexpect.spawn(VAX, [ini], cwd=cwd, encoding="latin1",
                               timeout=timeout)
        self.p.logfile_read = log

    def expect(self, pat, timeout=None):
        return self.p.expect(pat, timeout=timeout or self.p.timeout)

    def send(self, s):
        self.p.sendline(s)

    def sh(self, cmd, timeout=None):
        """Run a shell command and wait for its own end marker."""
        global N
        N += 1
        tag = f"@@E{N}"
        # The echoed command line shows the split tag, so only the output
        # of echo matches the pattern.
        self.p.sendline(f"{cmd}; echo {tag[:2]}''{tag[2:]}")
        self.p.expect(tag + r"\r?\n", timeout=timeout or self.p.timeout)
        return self.p.before

    def boot(self, howto, name=None, timeout=None):
        """Wait for the standalone boot prompt (RB_ASKNAME) and name a kernel."""
        if name:
            self.expect(":", timeout)
            self.send(name)
