"""Stage 2: The printout.

Builds raw serial-line captures, one file per terminal line. Each file holds
the bytes the line monitor saw in both directions: host output, echoed
keystrokes, erase (BS, 0x08) and line kill (^U, 0x15) characters, XON/XOFF
flow control, and bursts of line noise. The intruder's session is on one
line. The flag is the path of the file he overwrote with the setuid mail
mover.

Every date, name and place comes from config.json so the captures match
stage 1.
"""
import datetime as dt
import os
import random

from common import BILLABLE, flag

BS, KILL, XON, XOFF = "\x08", "\x15", "\x11", "\x13"
CRLF = "\r\n"
KERNEL_BUILT = "Mon Nov 16 10:12:44 GMT 1987"
SH_SIZE = 23552  # size of /bin/sh in the 4.3BSD distribution


class Line:
    def __init__(self, rng):
        self.rng = rng
        self.buf = []

    def out(self, text, noisy=False):
        for ch in text.replace("\n", CRLF):
            self.buf.append(ch)
            if noisy and self.rng.random() < 0.012:
                self.noise()
        if self.rng.random() < 0.05:
            self.buf.append(self.rng.choice([XOFF + XON, XON]))

    def noise(self):
        n = self.rng.randrange(1, 6)
        self.buf.append("".join(chr(self.rng.randrange(0x80, 0x100))
                                for _ in range(n)))

    def typed(self, keys):
        """Echo keystrokes as the host sends them back. Newline ends the line."""
        for ch in keys:
            if ch == KILL:
                self.buf.append(KILL + CRLF)
            elif ch == "\n":
                self.buf.append(CRLF)
            else:
                self.buf.append(ch)

    def cmd(self, prompt, keys, output="", noisy=False):
        self.out(prompt)
        self.typed(keys + "\n")
        if output:
            self.out(output, noisy)

    def eof(self, prompt):
        self.out(prompt)
        self.buf.append("^D" + CRLF)

    def data(self):
        return "".join(self.buf).encode("latin-1")


def who_line(user, tty, when):
    return f"{user:<8} {tty:<7} {when.strftime('%b %d %H:%M')}\n"


def lastlog(when):
    return when.strftime("%a %b %d %H:%M:%S %Y")


def motd(cfg):
    closed = cfg.get("closed_days", [])
    month = dt.date(cfg["year"], cfg["month"], 1)
    lines = [f"Welcome to {cfg['host']}, {cfg['lab_name']}.",
             "Report problems to cratchit."]
    if closed:
        days = " and ".join(month.replace(day=d).strftime("%d %b").lstrip("0")
                            for d in closed)
        lines.append(f"Office closed {days}. The machine stays up.")
    return "\n".join(lines) + "\n\n"


def banner(L, cfg, tty, user, last, pw=True):
    L.out(CRLF + f"4.3 BSD UNIX ({cfg['host']}) ({tty})" + CRLF + CRLF)
    L.out("login: ")
    L.typed(user + "\n")
    if pw:
        L.out("Password:")
        L.out(CRLF)
    if last:
        L.out(f"Last login: {last} on {tty}\n")
    L.out(f"4.3 BSD UNIX #3: {KERNEL_BUILT}\n\n")
    L.out(motd(cfg))


def header(L, cfg, tty, when, on=True):
    word = "ON " if on else "OFF"
    L.out(f"*** {cfg['host'].upper()} LINE MONITOR  {tty.upper()}  "
          f"CAPTURE {word} {when.strftime('%d-%b-%y %H:%M').upper()} ***\n")


def intruder_capture(cfg, rng):
    it = cfg["intruder"]
    tty = it["tty"]
    t0 = dt.datetime.fromisoformat(it["capture_night"])
    planted, decoy, mover = it["planted_file"], it["decoy_target"], it["mail_mover"]
    dropper, hidden, backup = it["dropper"], it["hidden_shell"], it["backup_copy"]
    new, uid = it["new_account"], it["new_account_uid"]
    pw_line = (f"{new}::{uid}:10:{it['new_account_gecos']}:"
               f"{it['new_account_home']}:/bin/csh")
    stolen = it["stolen_account"]
    atrun_fires = t0.replace(minute=0) + dt.timedelta(
        minutes=(t0.minute // 10 + 1) * 10)
    L = Line(rng)
    P = "% "

    # Christmas Eve, on the dead partner's account.
    header(L, cfg, tty, t0 - dt.timedelta(minutes=1))
    banner(L, cfg, tty, stolen,
           lastlog(dt.datetime.fromisoformat(it["stolen_last_login"])))
    L.cmd(P, "who", (
        who_line("cratchit", "tty02", t0.replace(hour=17, minute=2))
        + who_line(stolen, tty, t0)), noisy=True)
    L.cmd(P, "ps ax", (
        "  PID TT STAT  TIME COMMAND\n"
        "    0 ?  D     0:31 swapper\n"
        "    1 ?  I     0:02 init\n"
        "    2 ?  D     0:00 pagedaemon\n"
        "   71 ?  I     0:09 /etc/cron\n"
        "   77 ?  I     0:01 /usr/lib/lpd\n"
        " 3902 02 I     0:00 -csh (cratchit)\n"
        f" 4471 07 S     0:00 -csh ({stolen})\n"
        " 4479 07 R     0:00 ps ax\n"), noisy=True)
    L.cmd(P, f"cp {planted} {backup}")
    L.cmd(P, f"cat > {dropper}")
    L.typed("#!/bin/sh\n")
    L.typed(f"echo '{pw_line}' >> /etc/passwd\n")
    L.typed(f"cp /bin/sh {hidden}\n")
    L.typed(f"chmod 47555{BS} {hidden}\n")
    L.buf.append("^D" + CRLF)
    L.cmd(P, f"chmod 755 {dropper}")
    # First try is killed with ^U. Second try has a typo fixed with BS.
    good = os.path.basename(planted)
    typo = good[:-2] + "b" + BS + good[-2:] if len(good) > 2 else good
    L.out(P)
    L.typed(f"{mover} {dropper} {decoy}{KILL}")
    L.typed(f"{mover} {dropper} {os.path.dirname(planted)}/{typo}\n")
    L.cmd(P, "sleep 600")
    L.cmd(P, f"grep {new} /etc/passwd", pw_line + "\n")
    L.cmd(P, f"ls -l {hidden}",
          f"-rwsr-xr-x  1 root        {SH_SIZE} "
          f"{atrun_fires.strftime('%b %d %H:%M')} {hidden}\n")
    L.cmd(P, hidden)
    L.cmd("# ", f"cp {backup} {planted}")
    L.cmd("# ", f"rm {backup}")
    L.eof("# ")
    L.cmd(P, f"rm {dropper}")
    L.cmd(P, "ls -a", ".\n..\n.cshrc\n.login\n.plan\nledgers\n")
    L.cmd(P, "logout")
    header(L, cfg, tty, t0 + dt.timedelta(minutes=23), on=False)

    # Christmas night: the new account logs in with no password.
    t1 = t0 + dt.timedelta(days=1, minutes=11)
    header(L, cfg, tty, t1 - dt.timedelta(minutes=1))
    banner(L, cfg, tty, new, None, pw=False)
    L.out(f"No directory! Logging in with home=/\n")
    L.cmd(P, "who", who_line(new, tty, t1), noisy=True)
    L.cmd(P, hidden)
    L.cmd("# ", "ls /usr/spool/mail",
          "cratchit\nfezziwig\nfred\nroot\nscrooge\ntopper\n")
    L.cmd("# ", f"grep -l -i marley /usr/spool/mail/*",
          "/usr/spool/mail/root\n", noisy=True)
    sent = t0.replace(hour=16, minute=47, second=3)
    L.cmd("# ", "more /usr/spool/mail/root", (
        f"From scrooge {sent.strftime('%a %b %d %H:%M:%S %Y')}\n"
        "To: root\nSubject: Marley's account\n\n"
        "Cratchit,\n\n"
        "Leave Marley's account where it is. Closing it means paperwork,\n"
        "and paperwork costs money.\n\nE.S.\n"
        "--More--(91%)"))
    L.typed("q\n")
    L.eof("# ")
    L.cmd(P, "logout")
    header(L, cfg, tty, t1 + dt.timedelta(minutes=13), on=False)
    return L.data()


# keys typed, canned output, process names lastcomm would record
BENIGN_CMDS = [
    ("ls", "accounts.dat\tdec.ledger\tletters\tnotes\trates.awk\trun.sh\n",
     ["ls"]),
    ("date", None, ["date"]),
    ("awk -f rates.awk accounts.dat",
     "  INTEREST DUE      412.06\n  ACCOUNTS           38\n", ["awk"]),
    ("sort -t: +2 accounts.dat | tail -3",
     "BLYTH:0612:118.40\nCOGGINS:0710:204.75\nDAWLISH:0711:91.10\n",
     ["sort", "tail"]),
    ("mail", "No mail.\n", ["mail"]),
    ("who", None, ["who"]),
    ("lpr dec.ledger", "", ["lpr"]),
    ("cat run.sh", "#!/bin/sh\nawk -f rates.awk accounts.dat > dec.ledger\n",
     ["cat"]),
    ("df", "Filesystem  kbytes    used   avail capacity  Mounted on\n"
           "/dev/ra0a     7429    5904     782    88%    /\n"
           "/dev/ra0g   144255  118024   11806    91%    /usr\n", ["df"]),
]


def benign_users(cfg):
    skip = {"scrooge", cfg["intruder"]["stolen_account"]}
    return [b[0] for b in BILLABLE if b[0] not in skip]


def benign_sessions(cfg):
    """Plan every benign captured session. Stage 1 can import this so its
    lastcomm shows the same sessions. Returns a list of dicts:
    tty, user, start, end, cmds=[(time, keys, output, process names)]."""
    rng = random.Random(cfg["seed"] + 3)
    y, m = cfg["year"], cfg["month"]
    closed = set(cfg.get("closed_days", []))
    capture_day = dt.datetime.fromisoformat(cfg["intruder"]["capture_night"]).day
    open_days = [d for d in range(capture_day - 6, capture_day + 8)
                 if d not in closed and dt.date(y, m, d).weekday() < 5]
    users = benign_users(cfg)
    plans = []
    for tty in cfg["benign_ttys"]:
        for d in sorted(rng.sample(open_days, 3)):
            user = rng.choice(users)
            t = dt.datetime(y, m, d, rng.choice([9, 10, 14, 15, 16]),
                            rng.randrange(60))
            start, cmds = t, []
            for _ in range(rng.randrange(4, 9)):
                keys, outp, procs = rng.choice(BENIGN_CMDS)
                t += dt.timedelta(minutes=rng.randrange(1, 9))
                cmds.append((t, keys, outp, procs))
            plans.append(dict(tty=tty, user=user, start=start,
                              end=t + dt.timedelta(minutes=1), cmds=cmds))
    return plans


def benign_capture(cfg, rng, plans):
    L = Line(rng)
    for p in plans:
        tty, user, t0 = p["tty"], p["user"], p["start"]
        header(L, cfg, tty, t0)
        prev = (t0 - dt.timedelta(days=1)).replace(hour=16,
                                                   minute=40 + t0.day % 10)
        banner(L, cfg, tty, user, lastlog(prev))
        for t, c, outp, _procs in p["cmds"]:
            if c == "date":
                outp = t.strftime(f"%a %b %d %H:%M:%S {cfg['timezone']} %Y") + "\n"
            if c == "who":
                outp = who_line(user, tty, t0)
            keys = c
            r = rng.random()
            if r < 0.25 and len(c) > 3:
                k = rng.randrange(1, len(c))
                keys = c[:k] + "x" + BS + c[k:]
            elif r < 0.33:
                keys = "ls -l" + KILL + c
            L.cmd("% ", keys, outp or "", noisy=rng.random() < 0.4)
        L.cmd("% ", "logout")
        header(L, cfg, tty, p["end"], on=False)
    return L.data()


def build(cfg, outdir):
    rng = random.Random(cfg["seed"] + 2)
    capdir = os.path.join(outdir, "captures")
    os.makedirs(capdir, exist_ok=True)
    plans = benign_sessions(cfg)
    with open(os.path.join(capdir, f"{cfg['intruder']['tty']}.cap"), "wb") as f:
        f.write(intruder_capture(cfg, rng))
    for tty in cfg["benign_ttys"]:
        with open(os.path.join(capdir, f"{tty}.cap"), "wb") as f:
            f.write(benign_capture(cfg, rng,
                                   [p for p in plans if p["tty"] == tty]))
    month = dt.date(cfg["year"], cfg["month"], 1)
    with open(os.path.join(outdir, "README.txt"), "w") as f:
        f.write(README.format(prefix=cfg["flag_prefix"], host=cfg["host"],
                              lab=cfg["lab_name"],
                              month=month.strftime("%B %Y").upper()))
    return flag(cfg, cfg["intruder"]["planted_file"])


README = """\
{lab}
LINE MONITOR CAPTURES, {month}

Clients had complained of noise on the dial-in lines, so Cratchit
clipped a line monitor onto the incoming terminal lines on {host} in
mid December. It sits on the wire, outside the machine, so nobody
logged in can see it. Nobody read the paper until Mr Scrooge went
looking for his missing pence.

Each .cap file is one terminal line. It holds the raw bytes the monitor
saw in both directions, merged: host output, keystrokes as the host
echoed them, and whatever noise the telephone line added. Nothing is
cleaned up.

Find the session that does not belong. The visitor used a setuid mail
helper to move a file of his own over a file in a system directory.
Which file did he replace?

FLAG FORMAT:  {prefix}{{<full path of the replaced file>}}
"""
