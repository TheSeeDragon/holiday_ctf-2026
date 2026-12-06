#!/usr/bin/env python3
"""Container entrypoint: boot cornhill and hand the player a serial line.

1. Copy the cornhill disk into this session's tmpfs (sparse), so player
   changes vanish with the container. ludgate stays read-only and shared.
2. Start SIMH vax780 with the console on a pipe that only this script
   reads. The player never reaches the console, so never the sim> prompt
   (whose ! command would run programs in the container).
3. Answer the 4.3BSD boot prompts, go multi-user, wait for getty.
4. Relay the player's terminal to a DZ11 line over loopback telnet, as raw
   bytes with no escape character.

Exits when the player disconnects, the guest halts, or after IDLE seconds
with no input.
"""
import os
import select
import socket
import subprocess
import sys
import threading
import time

BOX = os.environ.get("BOX_DIR", "/box")
RUN = os.environ.get("RUN_DIR", "/run/box")
VAX = os.environ.get("VAX780", os.path.join(BOX, "vax780"))
PORT = int(os.environ.get("DZ_PORT", "2323"))
IDLE = int(os.environ.get("IDLE_SECONDS", str(45 * 60)))
BANNER = b"Connected to the VAX780 simulator DZ device"

INI = """\
set cpu 8m
set cpu idle
dep cpu idle_ipl 1
set tto 7b
set cr dis
set lpt dis
set rl dis
set hk dis
set ry dis
set ts dis
set tq dis
set tu dis
set rq0 ra81
att rq0 {run}/cornhill.disk
set rq1 ra81
att -r rq1 {box}/ludgate.disk
set dz lines=8
set dz 7b
att dz {port}
load {box}/boot 0
d r10 9
d r11 3
run 2
"""


def say(msg):
    sys.stdout.write(msg)
    sys.stdout.flush()


def sparse_copy(src, dst, chunk=65536):
    zero = bytes(chunk)
    with open(src, "rb") as i, open(dst, "wb") as o:
        while True:
            b = i.read(chunk)
            if not b:
                break
            if b == zero[:len(b)]:
                o.seek(len(b), 1)
            else:
                o.write(b)
        o.truncate()


class Console:
    """The simulator console, on pipes. Nothing here reaches the player."""

    def __init__(self, ini):
        # A pty, not a pipe: SIMH buffers console output on a pipe.
        self.fd, slave = os.openpty()
        self.p = subprocess.Popen([VAX, ini], cwd=RUN, stdin=slave, stdout=slave,
                                  stderr=slave, close_fds=True, start_new_session=True)
        os.close(slave)
        self.buf = b""

    def expect(self, pat, timeout=90):
        end = time.time() + timeout
        fd = self.fd
        while pat not in self.buf:
            left = end - time.time()
            if left <= 0 or self.p.poll() is not None:
                raise RuntimeError(f"console: no {pat!r}")
            r, _, _ = select.select([fd], [], [], left)
            if r:
                data = os.read(fd, 4096)
                if not data:
                    raise RuntimeError("console closed")
                self.buf += data
        self.buf = self.buf[self.buf.index(pat) + len(pat):]

    def send(self, data):
        os.write(self.fd, data)

    def drain(self):
        fd = self.fd
        def run():
            try:
                while os.read(fd, 4096):
                    pass
            except OSError:
                pass
        threading.Thread(target=run, daemon=True).start()


def boot():
    sparse_copy(os.path.join(BOX, "cornhill.disk"), os.path.join(RUN, "cornhill.disk"))
    ini = os.path.join(RUN, "box.ini")
    with open(ini, "w") as f:
        f.write(INI.format(run=RUN, box=BOX, port=PORT))
    c = Console(ini)
    c.expect(b"Boot")
    c.expect(b": ")
    c.send(b"ra(0,0)vmunix\r")
    c.expect(b"root device? ")
    c.send(b"ra0\r")
    c.expect(b"# ")
    c.send(b"\x04")      # ^D: leave single user, run /etc/rc, start getty
    c.drain()
    return c


def strip_telnet(data, state):
    """Drop telnet commands from SIMH's side. state carries partial ones."""
    out = bytearray()
    for b in data:
        s = state[0]
        if s == 0:
            if b == 255:
                state[0] = 1
            else:
                out.append(b & 0x7F)  # getty sends even parity
        elif s == 1:
            if b == 255:
                out.append(0x7F)
                state[0] = 0
            elif b in (251, 252, 253, 254):
                state[0] = 2
            elif b == 250:
                state[0] = 3
            else:
                state[0] = 0
        elif s == 2:
            state[0] = 0
        elif s == 3:
            if b == 255:
                state[0] = 4
        elif s == 4:
            state[0] = 0 if b == 240 else 3
    return bytes(out)


def connect_line(limit=120):
    """Connect to a DZ line and wait for getty's login prompt."""
    end = time.time() + limit
    state = [0]
    while time.time() < end:
        try:
            s = socket.create_connection(("127.0.0.1", PORT), timeout=2)
        except OSError:
            time.sleep(0.5)
            continue
        seen = b""
        t = time.time() + 20
        s.settimeout(1)
        while time.time() < t:
            try:
                d = s.recv(4096)
            except socket.timeout:
                s.sendall(b"\r")
                continue
            if not d:
                break
            seen += strip_telnet(d, state)
            if b"login: " in seen:
                lines = [l for l in seen.split(b"\n") if BANNER not in l]
                return s, b"\n".join(lines), state
        s.close()
        time.sleep(0.5)
    raise RuntimeError("no login prompt")


def relay(sock, first, state, console):
    stdin, stdout = sys.stdin.fileno(), sys.stdout.fileno()
    os.write(stdout, first)
    old = None
    if os.isatty(stdin):
        import termios
        import tty
        old = termios.tcgetattr(stdin)
        tty.setraw(stdin)
    sock.settimeout(None)
    last = time.time()
    try:
        while True:
            if console.p.poll() is not None:
                break  # the guest halted
            r, _, _ = select.select([stdin, sock], [], [], 30)
            if time.time() - last > IDLE:
                os.write(stdout, b"\r\n[idle too long, disconnected]\r\n")
                break
            if stdin in r:
                d = os.read(stdin, 1024)
                if not d:
                    break
                last = time.time()
                sock.sendall(d.replace(b"\xff", b"\xff\xff"))
            if sock in r:
                d = sock.recv(4096)
                if not d:
                    break
                os.write(stdout, strip_telnet(d, state))
    finally:
        if old is not None:
            import termios
            termios.tcsetattr(stdin, termios.TCSADRAIN, old)


def main():
    say("\r\nThe Ghost of Christmas Past takes you to Cornhill, 2 January 1988.\r\n"
        "Connecting to cornhill. This takes about ten seconds.\r\n"
        "To leave, close your SSH session (type Enter ~ . at the start of a line).\r\n")
    console = None
    try:
        console = boot()
        sock, first, state = connect_line()
        relay(sock, first, state, console)
    except Exception as e:  # never show a traceback to the player
        say(f"\r\nThe connection to cornhill failed ({type(e).__name__}). "
            "Please try again.\r\n")
        with open(os.path.join(RUN, "error.log"), "a") as f:
            f.write(f"{e!r}\n")
    finally:
        if console:
            console.p.kill()
        say("\r\nConnection closed.\r\n")


if __name__ == "__main__":
    main()
