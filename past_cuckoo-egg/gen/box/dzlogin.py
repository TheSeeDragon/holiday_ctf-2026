#!/usr/bin/env python3
"""Log in to a 4.3BSD guest over a SIMH DZ11 telnet port and run commands.

Usage: dzlogin.py PORT USER PASSWORD CMD [CMD ...]
Prints each command's output. Used for smoke tests and solve tests.
"""
import socket
import sys
import time

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240


class DZ:
    def __init__(self, port, host="127.0.0.1", timeout=60):
        self.s = socket.create_connection((host, port), timeout=timeout)
        self.s.settimeout(1)
        self.buf = b""
        self.timeout = timeout

    def _recv(self):
        data = self.s.recv(4096)
        if not data:
            raise EOFError("connection closed")
        out = bytearray()
        i = 0
        while i < len(data):  # strip telnet negotiation, refuse all options
            b = data[i]
            if b == IAC and i + 1 < len(data):
                cmd = data[i + 1]
                if cmd in (DO, DONT, WILL, WONT) and i + 2 < len(data):
                    opt = data[i + 2]
                    if cmd == DO:
                        self.s.sendall(bytes([IAC, WONT, opt]))
                    i += 3
                    continue
                if cmd == SB:
                    j = data.find(bytes([IAC, SE]), i)
                    i = j + 2 if j >= 0 else len(data)
                    continue
                i += 2
                continue
            out.append(b & 0x7F)
            i += 1
        self.buf += bytes(out)

    def expect(self, pat, timeout=None):
        pat = pat.encode() if isinstance(pat, str) else pat
        end = time.time() + (timeout or self.timeout)
        while pat not in self.buf:
            if time.time() > end:
                raise TimeoutError(f"waiting for {pat!r}, have {self.buf[-200:]!r}")
            try:
                self._recv()
            except socket.timeout:
                pass
        idx = self.buf.index(pat) + len(pat)
        before, self.buf = self.buf[:idx], self.buf[idx:]
        return before.decode("latin1")

    def send(self, s):
        self.s.sendall(s.encode() + b"\r")

    def login(self, user, password):
        for _ in range(10):
            self.send("")
            try:
                self.expect("login:", 5)
                break
            except TimeoutError:
                continue
        self.send(user)
        if password is not None:
            self.expect("assword:")
            self.send(password)
        # login flushes typeahead, so retry the prompt command until the
        # shell answers. csh and sh take different prompt syntax, and each
        # ignores the other's.
        for _ in range(15):
            time.sleep(1)
            self.buf = b""
            self.send("set prompt='@@P '; PS1='@@P '; export PS1")
            try:
                self.expect("@@P ", 3)
                break
            except TimeoutError:
                continue
        time.sleep(0.5)
        self.buf = b""
        self.send("")
        self.expect("@@P ")

    def run(self, cmd, timeout=None):
        """Run a command and return its output, up to a unique end tag."""
        self.n = getattr(self, "n", 0) + 1
        tag = f"@@E{self.n}"
        self.send(f"{cmd}; echo {tag[:3]}''{tag[3:]}")
        out = self.expect(tag + "\r\n", timeout)
        lines = out.replace("\r", "").split("\n")
        # Drop the echoed command line and the tag line.
        return "\n".join(l for l in lines[1:-1])


def main():
    port, user, pw = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    dz = DZ(port)
    dz.login(user, pw if pw != "-" else None)
    for cmd in sys.argv[4:]:
        print(f"$ {cmd}")
        print(dz.run(cmd))


if __name__ == "__main__":
    main()
