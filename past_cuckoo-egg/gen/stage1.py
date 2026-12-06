"""Stage 1: The missing pence.

Builds two December accounting views that disagree by a few pence:
  lastcomm.txt   Unix process accounting, printed by lastcomm
  ledger.txt     the firm's billing ledger, which skips accounts that
                 have no billing address (the intruder's new account)
"""
import calendar
import datetime as dt
import os
import random

from common import BILLABLE, LOCAL_TTYS, SYSTEM_ACCOUNTS, flag

# name, min cpu s, max cpu s, weight
POOL = [
    ("ls", 0.01, 0.15, 30), ("vi", 0.05, 2.5, 18), ("cat", 0.01, 0.3, 12),
    ("more", 0.02, 0.6, 10), ("grep", 0.02, 1.2, 8), ("mail", 0.05, 0.9, 6),
    ("f77", 1.0, 14.0, 4), ("cc", 0.6, 8.0, 3), ("ld", 0.3, 3.0, 3),
    ("a.out", 2.0, 140.0, 4), ("troff", 0.5, 12.0, 4), ("lpr", 0.02, 0.2, 5),
    ("make", 0.05, 0.6, 2), ("sort", 0.05, 4.0, 4), ("awk", 0.05, 3.0, 5),
    ("bc", 0.01, 0.5, 3), ("rm", 0.01, 0.1, 6), ("cp", 0.01, 0.4, 4),
    ("mv", 0.01, 0.08, 3), ("ps", 0.1, 0.6, 2), ("who", 0.02, 0.1, 2),
    ("sh", 0.02, 0.4, 4), ("csh", 0.1, 1.5, 3), ("date", 0.0, 0.03, 2),
    ("tar", 0.2, 5.0, 1), ("ingres", 0.5, 30.0, 3),
]
WEIGHTS = [p[3] for p in POOL]


def hs(seconds):
    """Seconds to hundredths of a second, the unit lastcomm prints."""
    return int(round(seconds * 100))


def hs_per_penny(cfg):
    per = 3600 / cfg["rate_per_cpu_hour"]
    assert per == int(per), "rate must divide 3600 so each penny is whole hs"
    return int(per)


def intruder_entries(cfg):
    """Fixed entries that match the stage 2 capture and later use of the
    new account."""
    it = cfg["intruder"]
    t0 = dt.datetime.fromisoformat(it["capture_night"])
    tty, stolen, new = it["tty"], it["stolen_account"], it["new_account"]
    hidden = os.path.basename(it["hidden_shell"])
    E = []

    def add(minute, cmd, user, sec, flags="-", tty_=tty):
        E.append(dict(start=t0 + dt.timedelta(minutes=minute), cmd=cmd,
                      flags=flags, user=user, tty=tty_, hs=hs(sec)))

    # The capture night, on the dead partner's account.
    add(0, "csh", stolen, 0.62)
    add(1, "who", stolen, 0.05)
    add(1, "ps", stolen, 0.31)
    add(2, "cp", stolen, 0.04)
    add(3, "cat", stolen, 0.03)
    add(5, "chmod", stolen, 0.02)
    add(6, it["mail_mover"], stolen, 0.09, "S")
    add(7, "sleep", stolen, 0.01)
    # cron fires atrun on the next ten minutes. The planted script runs as root.
    add(9, "atrun", "root", 0.03, "S", "__")
    add(9, "sh", "root", 0.04, "S", "__")
    add(9, "cp", "root", 0.02, "S", "__")
    add(9, "chmod", "root", 0.01, "S", "__")
    add(17, "grep", stolen, 0.11)
    add(18, "ls", stolen, 0.06)
    add(19, hidden, stolen, 0.08, "S")
    add(20, "cp", stolen, 0.03, "S")
    add(20, "rm", stolen, 0.02, "S")
    add(21, "rm", stolen, 0.01)
    add(22, "ls", stolen, 0.04)

    # Later nights on the new account, over the holidays when the office is
    # shut. (days after the capture night, hour, minute, cmd, cpu s, flags)
    new_cmds = [
        (1, 23, 52, "csh", 0.71, "-"), (1, 23, 53, "who", 0.06, "-"),
        (1, 23, 54, hidden, 0.12, "S"), (1, 23, 55, "ls", 0.33, "S"),
        (1, 23, 58, "grep", 3.04, "S"), (1, 0, 4, "more", 1.92, "S"),
        (3, 0, 12, "csh", 0.68, "-"), (3, 0, 12, "who", 0.05, "-"),
        (3, 0, 13, "ps", 0.29, "-"), (3, 0, 14, hidden, 0.10, "S"),
        (3, 0, 15, "cat", 0.47, "S"), (3, 0, 16, "chmod", 0.02, "S"),
        (3, 0, 19, "grep", 2.52, "S"),
        (3, 0, 26, "mail", 0.83, "S"), (3, 0, 31, "rm", 0.04, "S"),
        (4, 23, 40, "csh", 0.53, "-"),
        # Night of 29 to 30 Dec: he reads what the su trojan caught.
        (5, 0, 7, "csh", 0.61, "-"), (5, 0, 8, "who", 0.04, "-"),
        (5, 0, 9, "cat", 0.04, "-"),
    ]
    # 29 Dec 09:14: Cratchit types su, gets the trojan planted in his ~/bin
    # on 28 Dec, and tries again. Whole pence, so the ledger still balances.
    fire = t0.replace(hour=9, minute=14) + dt.timedelta(days=5)
    for minute, cmd, sec, fl in [(0, "stty", 0.02, "-"), (0, "stty", 0.02, "-"),
                                 (0, "date", 0.01, "-"), (0, "mv", 0.02, "-"),
                                 (0, "su", 0.03, "-"), (1, "su", 0.10, "S")]:
        E.append(dict(start=fire + dt.timedelta(minutes=minute), cmd=cmd,
                      flags=fl, user="cratchit", tty="tty02", hs=hs(sec)))

    total = sum(hs(c[4]) for c in new_cmds)
    want = hs(it["unbilled_seconds"])
    assert total == want, f"{new} total {total} != {want}"
    base = t0.replace(hour=0, minute=0)
    for day, hh, mm, cmd, sec, flags in new_cmds:
        d = base + dt.timedelta(days=day + (1 if hh < 12 else 0))
        E.append(dict(start=d.replace(hour=hh, minute=mm), cmd=cmd,
                      flags=flags, user=new, tty=tty, hs=hs(sec)))
    return E


# Logins hold a terminal from the first command until a few minutes after
# the last, so no two users share a line at once (stage 4 builds wtmp).
HOLD = dt.timedelta(minutes=5)


def reserved_lines(cfg):
    """Terminal time the fixed story events hold: (tty, start, end)."""
    eve = dt.datetime.fromisoformat(cfg["intruder"]["capture_night"])
    fire = eve.replace(hour=9, minute=14) + dt.timedelta(days=5)
    return [("tty01", eve.replace(hour=16, minute=40), eve.replace(hour=16, minute=55)),
            ("tty02", eve.replace(hour=16, minute=55), eve + dt.timedelta(hours=1)),
            ("tty02", fire - dt.timedelta(minutes=10), fire + dt.timedelta(minutes=10))]


def free_tty(rng, ttys, busy, start, end):
    cand = list(ttys)
    rng.shuffle(cand)
    for t in cand:
        if all(end + HOLD <= s or start >= e + HOLD for s, e in busy.get(t, [])):
            busy.setdefault(t, []).append((start, end))
            return t
    return None


def session_entries(rng, user, day, hour, n, ttys, busy):
    t = day.replace(hour=hour, minute=rng.randrange(60))
    out = [dict(start=t, cmd="csh", flags="-", user=user, tty=None,
                hs=hs(rng.uniform(0.1, 1.2)))]
    for _ in range(n):
        name, lo, hi, _w = rng.choices(POOL, WEIGHTS)[0]
        t += dt.timedelta(seconds=rng.randrange(5, 240))
        fl = "F" if name in ("sh", "csh") and rng.random() < 0.3 else "-"
        out.append(dict(start=t, cmd=name, flags=fl, user=user, tty=None,
                        hs=max(1, hs(rng.uniform(lo, hi)))))
    tty = free_tty(rng, ttys, busy, out[0]["start"], out[-1]["start"])
    if tty is None:
        return []  # every line busy: this user stayed home
    for e in out:
        e["tty"] = tty
    return out


def captured_entries(rng, cfg):
    """Sessions that stage 2 shows, so both stages tell the same story."""
    from stage2 import benign_sessions
    E = []
    for p in benign_sessions(cfg):
        E.append(dict(start=p["start"], cmd="csh", flags="-", user=p["user"],
                      tty=p["tty"], hs=hs(rng.uniform(0.1, 1.2))))
        for t, _keys, _out, procs in p["cmds"]:
            for proc in procs:
                E.append(dict(start=t, cmd=proc, flags="-", user=p["user"],
                              tty=p["tty"], hs=max(1, hs(rng.uniform(0.02, 1.5)))))
    # Christmas Eve, as the intruder's who, ps and mail reads show it.
    eve = dt.datetime.fromisoformat(cfg["intruder"]["capture_night"])
    E.append(dict(start=eve.replace(hour=16, minute=45), cmd="csh", flags="-",
                  user="scrooge", tty="tty01", hs=hs(0.4)))
    E.append(dict(start=eve.replace(hour=16, minute=47), cmd="mail", flags="-",
                  user="scrooge", tty="tty01", hs=hs(0.3)))
    E.append(dict(start=eve.replace(hour=17, minute=2), cmd="csh", flags="-",
                  user="cratchit", tty="tty02", hs=hs(0.7)))
    return E


def month_days(cfg):
    y, m = cfg["year"], cfg["month"]
    return [dt.datetime(y, m, d)
            for d in range(1, calendar.monthrange(y, m)[1] + 1)]


def background_entries(rng, cfg):
    closed = set(cfg.get("closed_days", []))
    # Monitored lines only carry the sessions stage 2 captured.
    # tty00 is the operator's terminal, used for dumps (system_entries).
    ttys = [t for t in LOCAL_TTYS
            if t not in cfg["benign_ttys"] and t != "tty00"]
    busy = {}
    for tty, a, b in reserved_lines(cfg):
        busy.setdefault(tty, []).append((a, b))
    E = []
    for login, *_ in BILLABLE:
        if login == cfg["intruder"]["stolen_account"]:
            continue  # the dead partner's account is idle until the intruder
        # Scrooge watches every penny, so he barely uses the machine.
        activity = 0.15 if login == "scrooge" else rng.uniform(0.4, 1.6)
        for day in month_days(cfg):
            if day.day in closed:
                continue
            p = 0.75 if day.weekday() < 5 else 0.15
            if rng.random() > p * min(activity, 1.0):
                continue
            for _ in range(rng.randrange(1, 4)):
                hour = rng.choice([8, 9, 10, 11, 13, 14, 15, 16, 17, 19])
                E += session_entries(rng, login, day, hour,
                                     int(rng.randrange(8, 40) * activity), ttys,
                                     busy)
    return E


def system_entries(rng, cfg):
    days = month_days(cfg)
    E = []
    t, end = days[0], days[-1].replace(hour=23, minute=59)
    while t <= end:
        if t.minute % 10 == 0:
            E.append(dict(start=t, cmd="atrun", flags="S", user="root",
                          tty="__", hs=hs(rng.uniform(0.01, 0.04))))
        if t.minute == 0 and t.hour % 4 == 0:
            for c in ("sh", "uucico", "uuxqt"):
                E.append(dict(start=t, cmd=c, flags="S", user="uucp",
                              tty="__", hs=hs(rng.uniform(0.05, 1.5))))
        if t.hour == 3 and t.minute == 15:
            for c in ("sh", "find", "rm", "sa", "accton"):
                E.append(dict(start=t, cmd=c, flags="S", user="root",
                              tty="__", hs=hs(rng.uniform(0.1, 9.0))))
        if t.hour == 2 and t.minute == 30:
            for c in ("expire", "sh", "news"):
                E.append(dict(start=t, cmd=c, flags="S", user="news",
                              tty="__", hs=hs(rng.uniform(0.5, 6.0))))
        if t.minute == 5 and t.hour % 2 == 0:
            E.append(dict(start=t, cmd="lpd", flags="-", user="daemon",
                          tty="__", hs=hs(rng.uniform(0.01, 0.2))))
        t += dt.timedelta(minutes=5)
    closed = set(cfg.get("closed_days", []))
    for _ in range(40):
        d = rng.choice([d for d in days if d.day not in closed])
        d = d.replace(hour=rng.randrange(8, 18), minute=rng.randrange(60))
        for c in ("csh", "dump", "mt", "ls"):
            E.append(dict(start=d, cmd=c, flags="S", user="operator",
                          tty="tty00", hs=hs(rng.uniform(0.05, 20.0))))
    return E


def round_user_to_pence(entries, step):
    """Nudge the largest entry so the user's total is a whole number of pence."""
    r = sum(e["hs"] for e in entries) % step
    if r:
        max(entries, key=lambda e: e["hs"])["hs"] += step - r


def entries(cfg):
    """Every lastcomm entry for the month, newest first, plus the ledger
    figures. Stage 4 rebuilds cornhill's acct and wtmp from these."""
    rng = random.Random(cfg["seed"])
    it = cfg["intruder"]
    step = hs_per_penny(cfg)
    cur = cfg["currency"]
    total_pence = int(round(cfg["unix_total"] * 100))
    gap_hs = hs(it["unbilled_seconds"])
    assert gap_hs % step == 0, "unbilled_seconds must be whole pence"
    target = total_pence * step

    intr = intruder_entries(cfg)
    round_user_to_pence([e for e in intr if e["user"] == it["stolen_account"]],
                        step)
    intr_billable = sum(e["hs"] for e in intr
                        if e["user"] not in SYSTEM_ACCOUNTS)

    bg = background_entries(rng, cfg) + captured_entries(rng, cfg)
    remaining = target - intr_billable
    f = remaining / sum(e["hs"] for e in bg)
    for e in bg:
        e["hs"] = max(1, int(round(e["hs"] * f)))
    by_user = {}
    for e in bg:
        by_user.setdefault(e["user"], []).append(e)
    for es in by_user.values():
        round_user_to_pence(es, step)
    residual = remaining - sum(e["hs"] for e in bg)
    assert residual % step == 0
    biggest = max(bg, key=lambda e: e["hs"])
    biggest["hs"] += residual
    assert biggest["hs"] > 0

    allE = bg + intr + system_entries(rng, cfg)
    allE.sort(key=lambda e: e["start"], reverse=True)
    return allE, step, total_pence, gap_hs


def build(cfg, outdir):
    it = cfg["intruder"]
    cur = cfg["currency"]
    allE, step, total_pence, gap_hs = entries(cfg)

    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "lastcomm.txt"), "w") as f_:
        for e in allE:
            f_.write("%-10s %-3s %-8s %-6s %6.2f secs %s\n" % (
                e["cmd"][:10], e["flags"], e["user"], e["tty"],
                e["hs"] / 100, e["start"].strftime("%a %b %d %H:%M")))

    # Ledger: billable accounts only. The new account has no billing address.
    usage = {}
    for e in allE:
        usage[e["user"]] = usage.get(e["user"], 0) + e["hs"]
    lines, billed = [], 0
    for login, acct, client, addr in sorted(BILLABLE, key=lambda b: b[1]):
        u = usage.get(login, 0)
        assert u % step == 0
        pence = u // step
        billed += pence
        lines.append("%-6s %-8s %-22s %-17s %10.2f %10.2f" % (
            acct, login, client, addr, u / 100, pence / 100))
    assert billed == total_pence - gap_hs // step, (billed, total_pence)

    month = month_days(cfg)[0]
    width = 6 + 1 + 8 + 1 + 22 + 1 + 17 + 1 + 10 + 1 + 10
    with open(os.path.join(outdir, "ledger.txt"), "w") as f_:
        f_.write(f"{cfg['lab_name']}   CORNHILL, LONDON\n")
        f_.write(f"MACHINE TIME LEDGER   {month.strftime('%B %Y').upper()}"
                 f"   SYSTEM {cfg['host'].upper()}\n")
        f_.write("RATE %s %.2f PER CPU HOUR\n\n" % (cur, cfg["rate_per_cpu_hour"]))
        f_.write("%-6s %-8s %-22s %-17s %10s %10s\n" % (
            "ACCT", "LOGIN", "CLIENT", "BILLING ADDRESS", "CPU SEC",
            "CHARGE"))
        f_.write("-" * width + "\n")
        f_.write("\n".join(lines) + "\n")
        f_.write("-" * width + "\n")
        f_.write("%*s %10.2f\n\n" % (width - 11, "TOTAL BILLED", billed / 100))
        f_.write("NOTE  SYSTEM ACCOUNTS (%s) ARE NOT BILLED.\n"
                 % " ".join(SYSTEM_ACCOUNTS).upper())
        f_.write("NOTE  ACCOUNTS WITH NO BILLING ADDRESS ON FILE ARE "
                 "NOT PRINTED.\n")
        f_.write("NOTE  OFFICE CLOSED %s.\n" % " AND ".join(
            month.replace(day=d).strftime("%d %b").upper()
            for d in cfg.get("closed_days", [])))

    nxt = (month.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    memo_day = nxt + dt.timedelta(days=1)
    with open(os.path.join(outdir, "README.txt"), "w") as f_:
        f_.write(README.format(
            lab=cfg["lab_name"], prefix=cfg["flag_prefix"], cur=cur,
            month=month.strftime("%B"),
            date=memo_day.strftime("%d %B %Y").lstrip("0"),
            total=total_pence / 100, billed=billed / 100,
            gap=gap_hs // step))
    return flag(cfg, f"{it['new_account']}_{it['unbilled_seconds']:.2f}")


README = """\
{lab}
CORNHILL, LONDON

TO:    B. Cratchit, Clerk
FROM:  E. Scrooge
DATE:  {date}
RE:    {month} machine time

Cratchit,

The machine's own accounts for {month} come to {cur} {total:,.2f} of
billable time. Your ledger billed our clients {cur} {billed:,.2f}. You
are {gap} pence short.

Do not tell me it is rounding. Every penny of that time was spent by
somebody, and somebody will pay for it. Find out who before you ask
me for another day off.

E.S.

Attached:
  lastcomm.txt   process accounting for {month}, newest first
  ledger.txt     the ledger we sent to clients

FLAG FORMAT:  {prefix}{{<login>_<unbilled CPU seconds, two decimals>}}
"""
