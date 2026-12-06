"""Stage 5: The trace.

Three parties trace the intruder's network calls, and each keeps its own
clock:

  ludgate_calls.log    TIDINGS gateway ludgate, London         GMT
  nordgate_calls.txt   NORDGATE international gateway, abroad  carrier's local time
  toll_records.txt     telephone office for the AURORA PADs    origin local time,
                                                               exchange clock fast
  directory.txt        subscribers who called those PADs
  README.txt           Cratchit's memo with the intruder's sessions (GMT)

Players convert every record to GMT, follow each session from ludgate to
the foreign PAD, and find the one subscriber whose calls cover all six. The
exchange clock runs fast, so the right subscriber's calls seem to start
after the sessions do until players correct for it. A decoy matches five
of six sessions if they don't.

Flag: Flag{<town>-<subscriber number, digits only>}

The intruder's sessions come from stage 4 (cornhill's wtmp and the ludgate
visit). The benign network sessions are the ones stage 2's line monitor
captured, so all stages agree.
"""
import datetime as dt
import os
import random

import stage4
from common import BILLABLE, flag

D = dt.datetime.fromisoformat
S = dt.timedelta(seconds=1)

# Fictional exchanges and subscribers in the two PAD districts.
TOWNS = [("Rovaniemi", "960"), ("Oulu", "981"), ("Kemi", "9698"),
         ("Sodankyla", "9693"), ("Kemijarvi", "9692"), ("Tornio", "9695")]
SURNAMES = ["Aho", "Heikkinen", "Hamalainen", "Jokela", "Kallio", "Karjalainen",
            "Koivisto", "Lappalainen", "Lehto", "Mattila", "Niemi", "Ojala",
            "Peltonen", "Rantanen", "Salo", "Tikkanen", "Turunen", "Vaara",
            "Virtanen", "Ylitalo"]
FIRMS = ["Lappi Timber Oy", "Arctic Freight", "Napapiiri Hotel", "Kemi Pulp Lab",
         "Oulu University Computing", "Lapland Polytechnic", "Pohjola Insurance",
         "Ounasvaara Ski School", "Aurora Data Services", "Reindeer Herders Assn"]
STREETS = ["Koskikatu", "Valtakatu", "Pohjolankatu", "Rovakatu", "Hallituskatu",
           "Isokatu", "Kauppakatu", "Torikatu", "Sairaalakatu", "Lapinkatu"]


def fmt(t):
    return t.strftime("%d-%b-%y %H:%M:%S").upper()


def dur(td):
    s = int(td.total_seconds())
    return f"{s // 60:3d}:{s % 60:02d}"


def intruder_sessions(cfg):
    """(on, off, ludgate line, service) in GMT, from stage 4's canon."""
    it, s4 = cfg["intruder"], cfg["stage4"]
    corn, _rows = stage4.build_cornhill(cfg)
    out = [(s["on"], s["off"], "tty07", "PASS CORNHILL") for s in corn.sessions
           if s["user"] in (it["stolen_account"], it["new_account"])]
    visit = D(s4["gateway_visit"])
    out.append((visit, visit + dt.timedelta(minutes=13, seconds=28),
                s4["gateway_line"], "LOCAL"))
    return sorted(out), corn.sessions


def build(cfg, outdir):
    s5 = cfg["stage5"]
    rng = random.Random(cfg["seed"] + 50)
    org = s5["origin"]
    car = s5["carrier"]
    skew = dt.timedelta(seconds=s5["exchange_skew_seconds"])
    to_car = dt.timedelta(hours=car["utc_offset"])
    to_org = dt.timedelta(hours=org["utc_offset"])
    w0, w1 = D(s5["window"][0]), D(s5["window"][1])
    gw = s5["intl_gateway_node"]
    lud = s5["ludgate_address"]
    rvn, oul = s5["pads"][0], s5["pads"][1]
    intr, sessions = intruder_sessions(cfg)

    # ------------------------------------------------ subscribers
    subs = {}   # number -> (name, street, town)
    def new_sub(town, area, name=None, street=None, number=None):
        while number is None or f"{area} {number}" in subs:
            number = f"{rng.randrange(10000, 99999)}"
        if name is None:
            name = rng.choice(FIRMS) if rng.random() < 0.3 else \
                f"{rng.choice(SURNAMES)}, {rng.choice('AEHJKLMPRST')}."
        if street is None:
            street = f"{rng.choice(STREETS)} {rng.randrange(1, 60)}"
        key = f"{area} {number}"
        subs[key] = (name, street, town)
        return key
    real = new_sub(org["city"], org["area"], org["subscriber"], org["street"], org["number"])
    decoy = new_sub(org["city"], org["area"], "Lehto, M.")
    pool = [new_sub(t, a) for t, a in TOWNS for _ in range(9 if t == "Rovaniemi" else 4)]

    # ------------------------------------------------ the intruder's path
    ludlog, carrier, toll = [], [], []
    busy = {}   # number -> [(start, end)] in true local time
    def free(sub, a, b):
        return all(b <= x or a >= y for x, y in busy.get(sub, []))
    def add_toll(sub, pad, start_true_org, end_true_org):
        # One telephone holds one call at a time. Pool calls move to a free
        # subscriber. The exchange clock gains: printed times run `skew` fast.
        if sub in pool:
            cands = [sub] + rng.sample(pool, len(pool))
            sub = next((c for c in cands if free(c, start_true_org, end_true_org)), None)
            if sub is None:
                return
        busy.setdefault(sub, []).append((start_true_org, end_true_org))
        toll.append((start_true_org + skew, sub, pad["dialin"], end_true_org - start_true_org))

    ports_busy = {}
    for on, off, line, service in intr:
        con = on - rng.randrange(3, 15) * S
        clr = off + rng.randrange(1, 5) * S
        port = rng.randrange(1, 25)
        ludlog.append((con, clr, f"{gw} 00{port:02d}", line, service, "DTE CLEAR"))
        cs = con + to_car - rng.randrange(2, 8) * S
        ce = clr + to_car + rng.randrange(1, 4) * S
        carrier.append((cs, ce, f"{s5['foreign_net']} PAD {rvn['name']} PORT {rng.randrange(1, 9)}",
                        f"TID {lud}", port))
        ts = cs - to_car + to_org - rng.randrange(20, 70) * S
        te = ce - to_car + to_org + rng.randrange(3, 30) * S
        add_toll(real, rvn, ts, te)
    # The decoy: on the same PAD around the same times, but his printed
    # times only fit if nobody corrects the exchange clock. He misses the
    # last session altogether.
    for on, off, _l, _s in intr[:-1]:
        a = on + to_org - rng.randrange(40, 110) * S
        b = off + to_org + rng.randrange(20, 90) * S
        busy.setdefault(decoy, []).append((a - skew, b - skew))
        toll.append((a, decoy, rvn["dialin"], b - a))

    # ------------------------------------------------ benign traffic
    # Network sessions to cornhill: exactly the dial-in sessions stage 2's
    # line monitor captured, from the client firms' TIDINGS addresses.
    client_node = {}
    user_addr = {}
    for login, _a, client, _addr in BILLABLE:
        node = client_node.setdefault(client, f"18{len(client_node) + 10:02d}")
        user_addr[login] = f"{node} {rng.randrange(100, 9999):04d}"
    for s in sessions:
        if s["tty"] in cfg["benign_ttys"] and w0 <= s["on"] < w1:
            con = s["on"] - rng.randrange(3, 15) * S
            clr = s["off"] + rng.randrange(1, 5) * S
            ludlog.append((con, clr, user_addr[s["user"]], "tty06", "PASS CORNHILL", "DTE CLEAR"))
    # Calls that never got past the login prompt, or found the line busy.
    days = (w1 - w0).days
    for _ in range(70):
        t = w0 + dt.timedelta(days=rng.randrange(days), hours=rng.choice(
            [8, 9, 10, 11, 13, 14, 15, 16, 17, 21, 23]), minutes=rng.randrange(60),
            seconds=rng.randrange(60))
        if rng.random() < 0.15:
            port = rng.randrange(1, 25)
            calling = f"{gw} 00{port:02d}"
            d = rng.randrange(8, 70) * S
            pad = rng.choice([rvn, oul, None])
            orig = (f"{s5['foreign_net']} PAD {pad['name']} PORT {rng.randrange(1, 9)}"
                    if pad else f"{car['name']} LOCAL {rng.randrange(100, 999)}")
            cs = t + to_car - rng.randrange(2, 8) * S
            carrier.append((cs, cs + d + 5 * S, orig, f"TID {lud}", port))
            if pad:
                ts = cs - to_car + to_org - rng.randrange(20, 70) * S
                add_toll(rng.choice(pool), pad, ts, ts + d + rng.randrange(30, 60) * S)
        else:
            calling = rng.choice(list(user_addr.values()))
            d = rng.randrange(4, 70) * S
        cause = "BUSY" if rng.random() < 0.25 else "NO LOGIN"
        ludlog.append((t, t if cause == "BUSY" else t + d, calling,
                       "--" if cause == "BUSY" else f"tty0{rng.randrange(0, 6)}",
                       "LOCAL", cause))

    # International traffic through NORDGATE to other TIDINGS hosts.
    other_hosts = [f"TID {rng.randrange(1700, 1899)} {rng.randrange(1, 999):04d}"
                   for _ in range(14)]
    other_hosts = [h for h in other_hosts if h != f"TID {lud}"]
    nets = [(s5["foreign_net"], [rvn, oul, {"name": "HKI-4"}, {"name": "TKU-1"},
                                 {"name": "JYV-2"}])]
    for _ in range(260):
        day = w0 + dt.timedelta(days=rng.randrange(days))
        hour = rng.choice([7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 20, 22])
        cs = day.replace(hour=hour, minute=rng.randrange(60), second=rng.randrange(60))
        d = dt.timedelta(seconds=rng.randrange(40, 3600))
        pad = rng.choice(nets[0][1])
        port = rng.randrange(1, 25)
        carrier.append((cs, cs + d, f"{s5['foreign_net']} PAD {pad['name']} PORT {rng.randrange(1, 9)}",
                        rng.choice(other_hosts), port))
        if pad in (rvn, oul):
            ts = cs - to_car + to_org - rng.randrange(20, 70) * S
            add_toll(rng.choice(pool), pad, ts, cs + d - to_car + to_org + rng.randrange(3, 30) * S)
    # Local calls to the PADs that stayed inside the AURORA network.
    for _ in range(380):
        day = w0 + dt.timedelta(days=rng.randrange(days))
        hour = rng.choice([0, 1, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23])
        ts = day.replace(hour=hour, minute=rng.randrange(60), second=rng.randrange(60)) + to_org
        pad = rvn if rng.random() < 0.6 else oul
        add_toll(rng.choice(pool), pad, ts, ts + dt.timedelta(seconds=rng.randrange(30, 4200)))

    # ------------------------------------------------ write
    os.makedirs(outdir, exist_ok=True)
    ludlog.sort()
    with open(os.path.join(outdir, "ludgate_calls.log"), "w") as f:
        f.write(f"TIDINGS GATEWAY {cfg['stage4']['gateway'].upper()}  ADDRESS {lud}  "
                "INCOMING CALL LOG\nALL TIMES GMT\n\n")
        f.write(f"{'CONNECT':<19} {'CLEAR':<19} {'CALLING':<10} {'LINE':<6} "
                f"{'SERVICE':<14} CAUSE\n")
        for con, clr, calling, line, service, cause in ludlog:
            f.write(f"{fmt(con):<19} {fmt(clr):<19} {calling:<10} {line:<6} "
                    f"{service:<14} {cause}\n")
    carrier.sort()
    with open(os.path.join(outdir, "nordgate_calls.txt"), "w") as f:
        f.write(f"{car['name']} INTERNATIONAL GATEWAY, {car['place'].upper()}\n"
                f"CALL RECORDS, TIDINGS (UK) LINK, {w0:%d %b %Y} TO {w1:%d %b %Y}\n"
                f"TIMES ARE LOCAL ({car['place'].upper()})\n\n")
        f.write(f"{'REF':<7} {'START':<19} {'END':<19} {'ORIGIN':<26} "
                f"{'DESTINATION':<15} UK PORT\n")
        for i, (cs, ce, orig, dest, port) in enumerate(carrier):
            f.write(f"N{40000 + i * 7:<6} {fmt(cs):<19} {fmt(ce):<19} {orig:<26} "
                    f"{dest:<15} {port:02d}\n")
    toll.sort()
    with open(os.path.join(outdir, "toll_records.txt"), "w") as f:
        f.write("LAPLAND TELEPHONE DISTRICT\n"
                f"CALLS TO {s5['foreign_net']} NETWORK ACCESS NUMBERS\n"
                + "".join(f"  {p['dialin']}  PAD {p['name']} ({p['town'].upper()})\n"
                          for p in s5["pads"]) +
                "TIMES ARE LOCAL, FROM THE EXCHANGE CLOCK\n\n")
        f.write(f"{'DATE':<10} {'TIME':<8} {'CALLING':<12} {'CALLED':<10} {'DURATION':>8}\n")
        for t, sub, called, d in toll:
            f.write(f"{t:%d-%m-%y} {t:%H:%M:%S} {sub:<12} {called:<10} {dur(d):>8}\n")
    with open(os.path.join(outdir, "directory.txt"), "w") as f:
        f.write("SUBSCRIBER DIRECTORY EXTRACT\nNUMBERS THAT CALLED THE PADS IN THE PERIOD\n\n")
        for num in sorted(subs):
            name, street, town = subs[num]
            f.write(f"{num:<12} {name:<28} {street:<18} {town}\n")
    with open(os.path.join(outdir, "README.txt"), "w") as f:
        f.write(README.format(
            lab=cfg["lab_name"], gw=cfg["stage4"]["gateway"], host=cfg["host"],
            car=car["name"], place=car["place"], net=s5["foreign_net"],
            prefix=cfg["flag_prefix"],
            sessions="".join(
                f"  {cfg['host'] if svc.startswith('PASS') else cfg['stage4']['gateway']:<9}"
                f"{line:<7}{on:%a %d %b %H:%M} - {off:%H:%M}\n"
                for on, off, line, svc in intr)))
    town = subs[real][2]
    return flag(cfg, f"{town}-{real.replace(' ', '')}")


README = """\
{lab}
CORNHILL, LONDON

TO:    E. Scrooge
FROM:  B. Cratchit
DATE:  11 January 1988
RE:    Where the visitor calls from

Sir,

The visitor never dialled our lines direct. Every one of his sessions
came in over the TIDINGS network through our gateway, {gw}. These are
his sessions, from {host}'s and {gw}'s login records (GMT):

{sessions}
I asked everybody along the line for their records:

  ludgate_calls.log   TIDINGS: every call into {gw}.
  nordgate_calls.txt  {car}, the international gateway in {place}, for
                      the calls it passed to TIDINGS. They keep their
                      own local time.
  toll_records.txt    The telephone office that serves the two {net}
                      network access points the calls came from. Local
                      time again. Their engineer apologises: nobody has
                      set the exchange clock against the time signal
                      since the autumn, and he thinks it gains.
  directory.txt       Who owns the numbers in the toll records.

Every one of those sessions was one telephone call. Find the telephone.

B.C.

FLAG FORMAT:  {prefix}{{<town>-<calling number, digits only>}}
              e.g. {prefix}{{Anytown-12345678}}
"""


if __name__ == "__main__":
    import common
    cfg = common.load_config()
    out = os.path.join(common.CHALLENGES_DIR, "stage5")
    print(build(cfg, out))
