"""Stage 4: The cuckoo's nest.

Builds what goes onto the two 4.3BSD disks: the firm's machine (cornhill)
and its network gateway (ludgate). For each host it writes:

  <host>/files/...   file contents, at their path on the guest
  <host>/replay.sh   a timeline script the guest runs as root in single
                     user mode. It sets the clock before each step, so the
                     guest's own tools give every file a real 1987 mtime
                     and ctime.
  <host>/stage.tar   files/ and replay.sh, for the install tape

gen/box/build_disks.py writes the tar onto a tape and runs the replay in
SIMH. The players hunt three things the intruder left:

  a  a dormant uid 0 account on ludgate that never logged in
  b  a setuid root shell on ludgate, disguised as a troff macro file
  c  a password trojan in Cratchit's ~/bin on cornhill, and its log

Flag: Flag{<account>-<shell path>-<root password from the log>}
"""
import datetime as dt
import io
import os
import random
import tarfile

import bsdrec
import stage1
import stage2
import stage3
from common import BILLABLE, flag

D = dt.datetime.fromisoformat
STAGE = "/usr/tmp/s"  # where the guest unpacks the tape

KERNEL_OLD = ("4.3 BSD UNIX #1: Fri Jun  6 19:55:29 PDT 1986\n"
              "    karels@monet.Berkeley.EDU:/usr/src/sys/GENERIC\n")

KPATCH_C = r"""
#include <stdio.h>
char *malloc();
long lseek();
/* kpatch vmunix oldfile newfile: overwrite the first copy of old with new,
   padded with NULs to the same length. (No /sys headers on this system.) */
main(argc, argv)
	int argc; char **argv;
{
	char *buf, obuf[512], nbuf[512];
	int fd, ol, nl, i; long size;
	FILE *o, *n;
	o = fopen(argv[2], "r"); ol = fread(obuf, 1, sizeof obuf, o);
	n = fopen(argv[3], "r"); nl = fread(nbuf, 1, sizeof nbuf, n);
	if (nl > ol) { printf("kpatch: new longer\n"); exit(1); }
	while (nl < ol) nbuf[nl++] = '\0';
	fd = open(argv[1], 2);
	size = lseek(fd, 0L, 2); lseek(fd, 0L, 0);
	buf = malloc((int)size); read(fd, buf, (int)size);
	for (i = 0; i + ol <= size; i++)
		if (bcmp(buf + i, obuf, ol) == 0) {
			lseek(fd, (long)i, 0); write(fd, nbuf, ol);
			printf("kpatch: patched at %d\n", i); exit(0);
		}
	printf("kpatch: not found\n"); exit(1);
}
"""

CSHRC = "set history=40\nset prompt=\"% \"\numask 022\nsetenv TZNAME GMT\n"
LOGIN = ("set path=(/usr/ucb /bin /usr/bin /usr/local .)\n"
         "setenv TERM vt100\nset term=vt100\nbiff y\n")
CRATCHIT_LOGIN = ("set path=(~/bin /usr/ucb /bin /usr/bin /usr/local .)\n"
                  "setenv TERM vt100\nset term=vt100\nbiff y\n")

TROJAN = """#!/bin/csh -f
set u=root
if ($#argv > 0) set u=$1
echo -n "Password:"
stty -echo
set p=$<
stty echo
echo ""
echo "$u $p `date`" >> {log}
echo "Sorry"
mv ~/bin/su ~/bin/.su
"""

LEDGER_SH = """#!/bin/sh
# ledger: monthly machine time ledger for the clients
cd /usr/u/cratchit/ledgers
sa -m > sa.out
awk -f bill.awk sa.out | sort > ledger.`date +%m`
lpr ledger.`date +%m`
"""

WHOSON_SH = """#!/bin/sh
# whoson: who is on, and where from
who | sort
"""


class Host:
    """Files and timeline steps for one guest."""

    def __init__(self, name):
        self.name = name
        self.files = {}   # path on guest -> bytes
        self.steps = []   # (when, seq, [shell lines])
        self.prep = []    # shell lines for the first boot (kernel patches)

    def at(self, when, *lines):
        self.steps.append((when, len(self.steps), list(lines)))

    def put(self, path, data, when, uid=0, gid=0, mode=0o644):
        """Install a file at a moment, with owner and mode."""
        if isinstance(data, str):
            data = data.encode("latin-1")
        assert path not in self.files, path
        self.files[path] = data
        src = STAGE + "/files" + path
        self.at(when, f"cp {src} {path}", f"/etc/chown {uid} {path}",
                f"chgrp {gid} {path}", f"chmod {mode:o} {path}")

    def mkdir(self, path, when, uid=0, gid=0, mode=0o755):
        self.at(when, f"mkdir {path}", f"/etc/chown {uid} {path}",
                f"chgrp {gid} {path}", f"chmod {mode:o} {path}")

    def replay(self):
        out = ["#!/bin/sh", f"# replay for {self.name}: generated, do not edit",
               "PATH=/etc:/bin:/usr/ucb:/usr/bin; export PATH"]
        last = None
        for when, _seq, lines in sorted(self.steps, key=lambda s: (s[0], s[1])):
            if when != last:
                out.append(f"date {when:%y%m%d%H%M.%S} >/dev/null")
                last = when
            out += lines
        out.append("sync; sync")
        out.append("echo REPLAY-DONE")
        return "\n".join(out) + "\n"

    def prep_script(self):
        return "\n".join(["#!/bin/sh", f"# prep for {self.name}: generated",
                          "PATH=/etc:/bin:/usr/ucb:/usr/bin; export PATH"]
                         + self.prep + ["sync; sync", "echo PREP-DONE"]) + "\n"

    def write(self, outdir):
        hd = os.path.join(outdir, self.name)
        os.makedirs(hd, exist_ok=True)
        rep = self.replay()
        prep = self.prep_script()
        with open(os.path.join(hd, "replay.sh"), "w") as f:
            f.write(rep)
        with open(os.path.join(hd, "prep.sh"), "w") as f:
            f.write(prep)
        for path, data in self.files.items():
            p = os.path.join(hd, "files", path.lstrip("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
        # Old-style tar, fixed metadata, so the same config gives the same
        # bytes. The replay sets real owners, modes and times on the guest.
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as t:
            def add(name, data):
                ti = tarfile.TarInfo("./" + name)
                ti.size, ti.mtime, ti.mode = len(data), 568080000, 0o644
                t.addfile(ti, io.BytesIO(data))
            add("replay.sh", rep.encode())
            add("prep.sh", prep.encode())
            for path in sorted(self.files):
                add("files" + path, self.files[path])
        with open(os.path.join(hd, "stage.tar"), "wb") as f:
            f.write(buf.getvalue())


# ---------------------------------------------------------------- common

def base_prep(h, cfg, kernel_new, crontab, ttys_on):
    """Turn the stock 4.3BSD install into a 1987 machine of the firm."""
    t = D(cfg["stage4"]["install_date"])
    host = h.name
    h.files["/usr/tmp/kpatch.c"] = KPATCH_C.encode()
    h.files["/usr/tmp/kold"] = KERNEL_OLD.encode()
    h.files["/usr/tmp/knew"] = kernel_new.encode()
    s = STAGE + "/files/usr/tmp"
    # First boot: patch the kernel on disk. The replay runs after a reboot,
    # so the running kernel already keeps GMT when it sets the 1987 dates.
    h.prep += [
         # Berkeley's own accounts and home dirs go: this is a London firm.
         "rm -rf /usr/guest/*",
         f"cc -o /usr/tmp/kpatch {s}/kpatch.c",
         f"/usr/tmp/kpatch /vmunix {s}/kold {s}/knew",
         # GMT, not Pacific time: zero the kernel's timezone and dst.
         "echo '_tz?W 0' | adb -w /vmunix >/dev/null",
         "echo '_tz+4?W 0' | adb -w /vmunix >/dev/null",
         "rm -f /usr/tmp/kpatch"]
    h.at(t,
         f"sed -e 's/^hostname .*/hostname {host}/' /etc/rc.local > /tmp/rc",
         "cp /tmp/rc /etc/rc.local; rm -f /tmp/rc")
    h.put("/usr/lib/crontab", crontab, t)
    lines = ["#", "# name  getty                   type            status          comments", "#",
             'console "/etc/getty Console-1200" unknown       on secure']
    for i in range(8):
        st = "on " if f"tty0{i}" in ttys_on else "off"
        lines.append(f'tty0{i}   "/etc/getty std.9600"   vt100           {st} secure')
    for i in range(4):
        lines.append(f"ttyp{i}   none                    network")
    h.put("/etc/ttys", "\n".join(lines) + "\n", t)


def group_file(wheel):
    return ("wheel:*:0:" + ",".join(["root"] + wheel) + "\n"
            "daemon:*:1:daemon\nkmem:*:2:root\nsys:*:3:root\ntty:*:4:root\n"
            "operator:*:5:root\nnews:*:8:news\nstaff:*:10:root\n"
            "tidings:*:40:tidings\n")


def passwd_rows(text):
    rows = []
    for line in text.splitlines():
        p = line.split(":")
        rows.append(dict(login=p[0], hash=p[1], uid=int(p[2]), gid=int(p[3]),
                         gecos=p[4], home=p[5], shell=p[6]))
    return rows


def passwd_text(rows):
    return "".join(f"{r['login']}:{r['hash']}:{r['uid']}:{r['gid']}:"
                   f"{r['gecos']}:{r['home']}:{r['shell']}\n" for r in rows)


# ---------------------------------------------------------------- cornhill

def cornhill_sessions(cfg, rng):
    """Login sessions from stage 1's lastcomm entries, for wtmp."""
    allE = stage1.entries(cfg)[0]
    E = sorted([e for e in allE if e["tty"] != "__"], key=lambda e: e["start"])
    open_, out = {}, []
    for e in E:
        k = (e["user"], e["tty"])
        s = open_.get(k)
        if s and e["start"] - s["last"] < dt.timedelta(minutes=45):
            s["last"] = e["start"]
            continue
        s = dict(user=e["user"], tty=e["tty"], first=e["start"], last=e["start"])
        open_[k] = s
        out.append(s)
    it = cfg["intruder"]
    eve = D(it["capture_night"])
    for s in out:
        s["on"] = s["first"] - dt.timedelta(seconds=rng.randrange(8, 50))
        s["off"] = s["last"] + dt.timedelta(seconds=rng.randrange(40, 200))
        # Fixed times the captures and the story show.
        if s["user"] == it["stolen_account"]:
            s["on"], s["off"] = eve - dt.timedelta(seconds=25), eve + dt.timedelta(minutes=23)
        if s["user"] == "cratchit" and s["tty"] == "tty02" and s["first"].day == eve.day \
                and s["first"].hour == 17:
            s["off"] = eve + dt.timedelta(minutes=34)  # left on all evening
    return out


def build_cornhill(cfg):
    s4, it = cfg["stage4"], cfg["intruder"]
    rng = random.Random(cfg["seed"] + 40)
    h = Host(cfg["host"])
    base_prep(h, cfg,
              "4.3 BSD UNIX #3: Mon Nov 16 10:12:44 GMT 1987\n"
              f"    cratchit@{cfg['host']}:/usr/src/sys/CORNHILL\n",
              "0,10,20,30,40,50 * * * *\troot\t/usr/lib/atrun\n"
              "0 0,4,8,12,16,20 * * *\tuucp\t/usr/lib/uucp/uucico -r1\n"
              "15 3 * * *\troot\t/bin/sh /usr/adm/daily 2>&1 | mail root\n"
              "30 2 * * *\tnews\t/usr/lib/news/expire\n",
              [f"tty0{i}" for i in range(8)])
    t0 = D(s4["install_date"])
    eve = D(it["capture_night"])

    # Devices for every line stage 1 names, and the gateway disk.
    h.at(t0, "cd /dev; sh MAKEDEV ra1 >/dev/null 2>&1; cd /",
         *[f"mknod /dev/tty{n:02d} c 1 {n}; chmod 622 /dev/tty{n:02d}"
           for n in range(8, 12)],
         "mkdir /mnt/ludgate")
    rc = (f"date {D(s4['box_date']):%y%m%d%H%M} >/dev/null\n"
          f"mount -r /dev/ra1a /mnt/{s4['gateway']} >/dev/null 2>&1\n"
          f"mount -r /dev/ra1h /mnt/{s4['gateway']}/usr >/dev/null 2>&1\n")
    h.files["/usr/tmp/rc.top"] = rc.encode()
    h.at(t0, f"(sed -n 1p /etc/rc.local; cat {STAGE}/files/usr/tmp/rc.top; "
             "sed 1d /etc/rc.local) > /tmp/rc",
         "cp /tmp/rc /etc/rc.local; rm -f /tmp/rc")
    h.put("/etc/group", group_file(cfg["stage3"]["wheel"]), t0)
    h.put("/etc/motd", "4.3 BSD UNIX\n" + stage2.motd(cfg), t0, mode=0o666)

    # Home directories. The firm moved its clients onto the machine over
    # 1987. Marley's account dates from 1980 and nobody has touched it.
    s3dir = "/tmp/_s3"
    stage3.build(cfg, s3dir)
    rows = passwd_rows(open(os.path.join(s3dir, "passwd")).read())
    uid = {r["login"]: r["uid"] for r in rows}
    h.mkdir("/usr/u", D(it["stolen_last_login"]) - dt.timedelta(days=201))
    for login, _acct, _client, _addr in BILLABLE:
        u, g = uid[login], (0 if login in cfg["stage3"]["wheel"] else 10)
        home = f"/usr/u/{login}"
        if login == it["stolen_account"]:
            when = D(it["stolen_last_login"]) - dt.timedelta(days=200)
        elif login == "cratchit":
            when = t0 + dt.timedelta(minutes=20)  # the sysadmin comes first
        else:
            when = t0 + dt.timedelta(days=rng.randrange(0, 20),
                                     minutes=rng.randrange(600))
        h.mkdir(home, when, u, g)
        h.put(home + "/.cshrc", CSHRC, when, u, g)
        h.put(home + "/.login", CRATCHIT_LOGIN if login == "cratchit" else LOGIN,
              when, u, g)
        if login == it["stolen_account"]:
            h.put(home + "/.plan", "Away.  Apply to E. Scrooge.\n", when, u, g)
            h.mkdir(home + "/ledgers", when, u, g)
    cr, crg = uid["cratchit"], 0
    h.mkdir("/usr/u/cratchit/bin", t0 + dt.timedelta(days=2), cr, crg)
    h.put("/usr/u/cratchit/bin/ledger", LEDGER_SH, t0 + dt.timedelta(days=2, hours=1),
          cr, crg, 0o755)
    h.put("/usr/u/cratchit/bin/whoson", WHOSON_SH, t0 + dt.timedelta(days=9, hours=3),
          cr, crg, 0o755)
    h.mkdir("/usr/u/cratchit/ledgers", t0 + dt.timedelta(days=2), cr, crg)

    # Christmas Eve 16:47: Scrooge's note, which the intruder reads later.
    sent = eve.replace(hour=16, minute=47, second=3)
    mail = {
        "root": (f"From scrooge {sent:%a %b %d %H:%M:%S %Y}\n"
                 "To: root\nSubject: Marley's account\n\nCratchit,\n\n"
                 "Leave Marley's account where it is. Closing it means paperwork,\n"
                 "and paperwork costs money.\n\nE.S.\n\n", sent),
    }
    for who, frm, subj, body, day in [
            ("cratchit", "scrooge", "Coal", "One lump. Not two.\n\nE.S.\n", 14),
            ("fezziwig", "cratchit", "Your account", "Your December statement is in the post.\n", 21),
            ("fred", "topper", "Party", "Christmas Day at yours, then. Bring the blind man's buff.\n", 23),
            ("scrooge", "cratchit", "Christmas Day", "May I have tomorrow, sir? It is only once a year.\n", 24),
            ("topper", "fred", "Re: Party", "Splendid.\n", 23)]:
        when = eve.replace(day=day, hour=11, minute=rng.randrange(60), second=rng.randrange(60))
        mail[who] = (f"From {frm} {when:%a %b %d %H:%M:%S %Y}\nTo: {who}\n"
                     f"Subject: {subj}\n\n{body}\n", when)
    for who, (text, when) in mail.items():
        h.put(f"/usr/spool/mail/{who}", text, when, uid.get(who, 0), 0, 0o600)

    # 24 Dec 23:50: the dropper runs as root from atrun.
    fire = eve.replace(minute=0) + dt.timedelta(minutes=(eve.minute // 10 + 1) * 10)
    h.put("/etc/passwd", open(os.path.join(s3dir, "passwd")).read(), fire)
    h.at(fire, "rm -f /etc/passwd.dir /etc/passwd.pag",
         "mkpasswd /etc/passwd")  # getpwnam reads the dbm copy
    h.at(fire, f"cp /bin/sh {it['hidden_shell']}", f"chmod 4755 {it['hidden_shell']}")

    # 28 Dec 00:15: the su trojan, written through .x, so root owns it.
    planted = D(s4["trojan_planted"])
    trojan = TROJAN.format(log=s4["trojan_log"])
    h.files[s4["trojan"] + ".src"] = trojan.encode()
    h.at(planted, f"cp {STAGE}/files{s4['trojan']}.src {s4['trojan']}")
    h.at(planted + dt.timedelta(seconds=41), f"chmod 755 {s4['trojan']}")

    # 29 Dec 09:14: Cratchit types su. The trojan logs and moves itself.
    fired = D(s4["trojan_fired"])
    rootpw = cfg["stage3"]["fixed"]["root"]
    tz = cfg["timezone"]
    h.put(s4["trojan_log"], f"root {rootpw} {fired:%a %b %d %H:%M:%S} {tz} {fired:%Y}\n",
          fired, cr, crg, 0o644)
    h.at(fired, f"mv {s4['trojan']} {s4['trojan_moved']}")

    # Logs. wtmp and lastlog go in last, after the final date step, because
    # date(1) itself writes to wtmp.
    sess = cornhill_sessions(cfg, rng)
    h.sessions = sess  # stage 5 traces the dial-in sessions
    pulled = D(s4["disk_pulled"])
    jan2 = pulled.replace(hour=9, minute=2, second=17)
    recs = [(t0 - dt.timedelta(minutes=12), "~", "reboot")]
    for s in sess:
        recs.append((s["on"], s["tty"], s["user"]))
        recs.append((s["off"], s["tty"], ""))
    recs.append((jan2, "tty02", "cratchit"))
    recs.sort(key=lambda r: r[0])
    wtmp = b"".join(bsdrec.utmp(line, name, "", when) for when, line, name in recs)
    ll = {}
    for when, line, name in recs:
        if name in uid:
            ll[uid[name]] = (when, line, "")
    end = pulled.replace(hour=17, minute=40)
    # Daily accounting at 03:15 condenses acct with sa and truncates it.
    h.at(pulled.replace(hour=3, minute=15), "cp /dev/null /usr/adm/acct")
    h.put("/usr/adm/wtmp", wtmp, end + dt.timedelta(minutes=1))
    h.put("/usr/adm/lastlog", bsdrec.lastlog_file(ll), end + dt.timedelta(minutes=1))
    h.at(end + dt.timedelta(minutes=2), f"rm -rf {STAGE}")
    return h, rows


# ---------------------------------------------------------------- ludgate

def build_ludgate(cfg, corn_rows):
    s4 = cfg["stage4"]
    rng = random.Random(cfg["seed"] + 41)
    gw = s4["gateway"]
    h = Host(gw)
    base_prep(h, cfg,
              "4.3 BSD UNIX #2: Mon Nov 16 11:02:17 GMT 1987\n"
              f"    cratchit@{cfg['host']}:/usr/src/sys/LUDGATE\n",
              "0,10,20,30,40,50 * * * *\troot\t/usr/lib/atrun\n"
              "5 * * * *\ttidings\t/usr/lib/tidings/padstat\n"
              "0 0,4,8,12,16,20 * * *\tuucp\t/usr/lib/uucp/uucico -r1\n",
              [f"tty0{i}" for i in range(8)])
    t0 = D(s4["install_date"]) + dt.timedelta(minutes=50)
    corn = {r["login"]: r for r in corn_rows}

    # Same root and cratchit hashes as cornhill: Cratchit reuses passwords.
    from stage3 import des_crypt, salt_for, strong_password
    def strong():
        return des_crypt(strong_password(rng), salt_for(rng))
    rows = [
        dict(corn["root"]),
        dict(login="daemon", hash="*", uid=1, gid=1, gecos="", home="/", shell=""),
        dict(login="operator", hash=strong(), uid=2, gid=5, gecos="Night Operator",
             home="/usr/lib/operator", shell="/bin/csh"),
        dict(login="uucp", hash="*", uid=4, gid=1, gecos="uucp",
             home="/usr/lib/uucp", shell="/usr/lib/uucp/uucico"),
        dict(login="tidings", hash="*", uid=40, gid=40, gecos="Tidings gateway",
             home="/usr/lib/tidings", shell="/bin/csh"),
        dict(login="news", hash="*", uid=6, gid=8, gecos="", home="/usr/lib/news",
             shell="/bin/csh"),
        dict(corn["scrooge"]), dict(corn["cratchit"]),
        dict(login="nobody", hash="*", uid=32767, gid=9999, gecos="Unprivileged user",
             home="/nonexistent", shell="/dev/null"),
    ]
    clean = list(rows)
    dorm = s4["dormant"]
    joe = dict(login=dorm["login"], hash=strong(), uid=0, gid=10,
               gecos=dorm["gecos"], home="/", shell="/bin/csh")
    i = [r["login"] for r in rows].index(dorm["after"]) + 1
    rows.insert(i, joe)
    uid = {r["login"]: r["uid"] for r in rows}

    h.put("/etc/group", group_file(["cratchit"]), t0)
    h.put("/etc/motd", "4.3 BSD UNIX\n"
          f"{gw}: TIDINGS gateway for {cfg['lab_name']}.\n"
          "Network callers for cornhill are passed through.\n\n", t0, mode=0o666)
    h.mkdir("/usr/u", t0)
    for login in ("scrooge", "cratchit"):
        r = corn[login]
        h.mkdir(r["home"], t0, r["uid"], r["gid"])
        h.put(r["home"] + "/.cshrc", CSHRC, t0, r["uid"], r["gid"])
        h.put(r["home"] + "/.login", LOGIN, t0, r["uid"], r["gid"])
    h.mkdir("/usr/lib/tidings", t0, 40, 40)
    h.put("/usr/lib/tidings/lines",
          "# TIDINGS gateway line table\n# line  use\n"
          + "".join(f"tty0{i}   {'pad   network caller' if i < 6 else 'pass  cornhill dial-in'}\n"
                    for i in range(8)),
          t0, 40, 40)
    h.put("/usr/lib/tidings/padstat", "#!/bin/sh\n# hourly line statistics\n"
          "date >> /usr/adm/padstat\n", t0, 40, 40, 0o755)
    # A clean passwd from install day, then the intruder's version.
    h.put("/etc/passwd.bak", passwd_text(clean), t0 + dt.timedelta(days=17))

    # The intruder's visit, by network call straight to the gateway.
    visit = D(s4["gateway_visit"])
    line = s4["gateway_line"]
    off = D(s4["accounting_off"])
    su_at = visit + dt.timedelta(seconds=89)
    added = off + dt.timedelta(seconds=118)
    h.put("/etc/passwd", passwd_text(rows), added)
    h.at(added, "rm -f /etc/passwd.dir /etc/passwd.pag", "mkpasswd /etc/passwd")
    h.at(added + dt.timedelta(seconds=52), f"cp /bin/sh {s4['hidden_tool']}",
         f"chmod 4755 {s4['hidden_tool']}")
    logout = visit + dt.timedelta(minutes=13, seconds=28)

    # Process accounting: 1 Dec until he turned it off.
    acct = []
    month = [D(f"1987-12-{d:02d}T00:00") for d in range(1, 32)]
    def rec(when, comm, user, tty, cpu, flag=0, el=None):
        acct.append((when, bsdrec.acct(comm, cpu * 0.7, cpu * 0.3,
                                        el if el is not None else cpu * 3 + 0.2,
                                        when, uid.get(user, 0), 0, tty, flag)))
    t = month[0]
    while t < off:
        if t.minute % 10 == 0:
            rec(t, "atrun", "root", None, rng.uniform(0.01, 0.05), bsdrec.ASU)
        if t.minute == 5:
            rec(t, "sh", "tidings", None, rng.uniform(0.02, 0.08))
            rec(t, "date", "tidings", None, rng.uniform(0.0, 0.02))
        if t.minute == 0 and t.hour % 4 == 0:
            for c in ("uucico", "uuxqt"):
                rec(t, c, "uucp", None, rng.uniform(0.1, 1.5), bsdrec.ASU)
        t += dt.timedelta(minutes=5)
    wt = [(t0 - dt.timedelta(minutes=5), "~", "reboot")]
    closed = set(cfg.get("closed_days", []))
    for day in month:
        if day >= off:
            break
        if day.day in closed:
            continue
        if day.weekday() in (1, 4):  # Cratchit checks the gateway Tue and Fri
            on = day.replace(hour=10, minute=rng.randrange(5, 50), second=rng.randrange(60))
            tt = on
            for c in ("csh", "who", "ps", "tail", "df", "ls", "vi", "who"):
                tt += dt.timedelta(seconds=rng.randrange(20, 200))
                rec(tt, c, "cratchit", "console", rng.uniform(0.02, 1.2))
            wt += [(on, "console", "cratchit"), (tt + dt.timedelta(minutes=2), "console", "")]
        if day.weekday() == 4:  # operator's Friday dump
            on = day.replace(hour=17, minute=rng.randrange(0, 20))
            for c in ("csh", "dump", "mt"):
                rec(on + dt.timedelta(minutes=2), c, "operator", "console",
                    rng.uniform(0.1, 9.0), bsdrec.ASU if c == "dump" else 0)
            wt += [(on, "console", "operator"), (on + dt.timedelta(minutes=24), "console", "")]
    # The intruder: who and ps as cratchit, then su. su execs a shell that
    # is still running when accounting stops, so only commands that ended
    # before 00:21 appear.
    rec(visit + dt.timedelta(seconds=31), "who", "cratchit", line, 0.05)
    rec(visit + dt.timedelta(seconds=54), "ps", "cratchit", line, 0.31)
    rec(off - dt.timedelta(seconds=40), "ls", "root", line, 0.12, bsdrec.ASU)
    acct.sort(key=lambda a: a[0])
    h.put("/usr/adm/acct", b"".join(a[1] for a in acct), off - dt.timedelta(seconds=40))

    wt += [(visit, line, "cratchit"), (logout, line, "")]
    pulled = D(s4["disk_pulled"])
    wt.append((pulled, "~", "shutdown"))
    wt.sort(key=lambda r: r[0])
    msgs = [(su_at, "su: cratchit on /dev/" + line),
            (pulled, "shutdown: halt by cratchit")]
    for d in month:
        if d.weekday() == 4 and d < off and d.day not in closed:
            msgs.append((d.replace(hour=17, minute=21), "dump: DUMP: DUMP IS DONE"))
    # syslog pads the day with a space: "Dec  4".
    msgs = [f"{w:%b} {w.day:2d} {w:%H:%M:%S} {gw} {m}" for w, m in sorted(msgs)]
    ll = {}
    for when, l, name in wt:
        if name in uid and name != "root":
            ll[uid[name]] = (when, l, "")
    h.put("/usr/adm/messages", "\n".join(msgs) + "\n", pulled)
    h.put("/usr/adm/wtmp", b"".join(bsdrec.utmp(l, n, "", w) for w, l, n in wt),
          pulled + dt.timedelta(seconds=30))
    h.put("/usr/adm/lastlog", bsdrec.lastlog_file(ll), pulled + dt.timedelta(seconds=30))
    h.at(pulled + dt.timedelta(minutes=1), f"rm -rf {STAGE}")
    return h


def answer(cfg):
    s4 = cfg["stage4"]
    return f"{s4['dormant']['login']}-{s4['hidden_tool']}-{cfg['stage3']['fixed']['root']}"


def build(cfg, outdir):
    corn, rows = build_cornhill(cfg)
    lud = build_ludgate(cfg, rows)
    corn.write(outdir)
    lud.write(outdir)
    with open(os.path.join(outdir, "README.txt"), "w") as f:
        f.write(README.format(lab=cfg["lab_name"], host=cfg["host"],
                              gw=cfg["stage4"]["gateway"],
                              prefix=cfg["flag_prefix"]))
    return flag(cfg, answer(cfg))


README = """\
{lab}
THE CUCKOO'S NEST

Mr Scrooge has had enough. On 2 January Cratchit pulled the disk out of
{gw}, the TIDINGS network gateway, and mounted it read-only on {host}
at /mnt/{gw}. Whoever got in over Christmas may have left more than one
way back. Find them all before he comes back again.

Log in to {host} with the clerk's account and the password you cracked.

Look for three things:
  1. an account on {gw} that should not be there, and has never been used
  2. a program on {gw} that hands out root, hidden where nobody looks
  3. a trap on {host} that caught somebody's password, and what it caught

FLAG FORMAT:  {prefix}{{<account>-<full path of the program>-<password>}}
"""


if __name__ == "__main__":
    import common
    cfg = common.load_config()
    out = os.path.join(common.CHALLENGES_DIR, "stage4")
    print(build(cfg, out))
