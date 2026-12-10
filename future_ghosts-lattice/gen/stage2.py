"""Stage 2, The broken hybrid. Two taps of the same Christmas Eve traffic, cut
from the stage 1 capture: one in the Camden Town branch, one in the
datacentre behind ludgate. The hybrid ClientHello spans two TCP segments, and
ludgate's branch DLP rule drops the flow when the hello doesn't fit in the
first one. The desktop app then quietly retries with classical groups."""
import os, struct, time
from common import CFG, DRBG, ROOT, Pcap, checksum, ip2b, l4_checksum, u16, targz
import stage1

TEXT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "text")
COUNTING = next(s["ip"] for s in CFG["stage1"]["services"] if s["id"] == "SM-07")


def parse(frame):
    ip = frame[14:34]
    tcp = frame[34:]
    src = ".".join(map(str, ip[12:16])); dst = ".".join(map(str, ip[16:20]))
    proto, ttl = ip[9], ip[8]
    if proto != 6:
        return src, dst, proto, ttl, None
    sp, dp, seq = struct.unpack(">HHI", tcp[:8])
    flags = tcp[13]
    data = tcp[(tcp[12] >> 4) * 4:]
    return src, dst, proto, ttl, (sp, dp, seq, flags, data)


def rewrite(frame, src=None, dst=None, ttl=None):
    ip = bytearray(frame[14:34])
    if src: ip[12:16] = ip2b(src)
    if dst: ip[16:20] = ip2b(dst)
    if ttl is not None: ip[8] = ttl
    ip[10:12] = b"\0\0"
    ip[10:12] = u16(checksum(bytes(ip)))
    l4 = bytearray(frame[34:])
    s = ".".join(map(str, ip[12:16])); d = ".".join(map(str, ip[16:20]))
    if ip[9] == 6:
        l4[16:18] = b"\0\0"
        l4[16:18] = u16(l4_checksum(s, d, 6, bytes(l4)))
    elif ip[9] == 17:
        l4[6:8] = b"\0\0"
        l4[6:8] = u16(l4_checksum(s, d, 17, bytes(l4)))
    return frame[:14] + bytes(ip) + bytes(l4)


def stamp(t):
    return time.strftime("%b %d %H:%M:%S", time.gmtime(t)).replace(" 0", "  ", 1)


def build():
    _, _, truth = stage1.build()
    pc, flows = truth["_pcap"], truth["_branch"]
    nat, pc_ip = CFG["branch_nat"], CFG["stage2"]["branch_pc"]
    failed = {f["failed_port"]: f for f in flows}
    retry = {f["retry_port"]: f for f in flows}
    rng = DRBG("stage2")

    branch, dc = Pcap(), Pcap()
    first_data = {}
    syns = []
    for t, _, frame in sorted(pc.pkts):
        src, dst, proto, ttl, tcp = parse(frame)
        # branch tap: everything to or from the branch NAT address, seen on the LAN side
        if nat in (src, dst):
            out = src == nat
            f2 = rewrite(frame, src=pc_ip if out else None, dst=None if out else pc_ip,
                         ttl=64 if out else ttl - 5)
            branch.pkts.append((t - 0.004 if out else t + 0.004, len(branch.pkts), f2))
        if tcp and COUNTING in (src, dst):
            sp, dp, seq, flags, data = tcp
            to_srv = dst == COUNTING
            cport = sp if to_srv else dp
            if flags & 0x02 and not flags & 0x10:
                syns.append((t, src, sp, dst, dp))
            if to_srv and data and cport in failed:
                first_data.setdefault(cport, seq)
                if seq != first_data[cport]:
                    continue  # dropped by ludgate, never reaches the datacentre
            dc.pkts.append((t + 0.003 if to_srv else t - 0.003, len(dc.pkts), rewrite(
                frame, ttl=ttl - 2 if to_srv else 64)))
        elif tcp and dst.startswith("198.51.100.") and tcp[3] & 0x02 and not tcp[3] & 0x10:
            syns.append((t, src, tcp[0], dst, tcp[1]))

    # ludgate log: one line per new flow, inspection lines for the branch DLP rule, and scanner noise
    t0 = min(s[0] for s in syns)
    lines = []
    for t, src, sp, dst, dp in syns:
        if src == nat and dst == COUNTING:
            rule = "BR-DLP-07"
        elif src == nat:
            rule = "BR-GEN-02"
        elif dp == 22:
            rule = "ADM-SSH-01"
        elif dp == 25:
            rule = "PUB-MAIL-01"
        else:
            rule = "PUB-WEB-01"
        lines.append((t, f"flow-open rule={rule} action=permit proto=tcp src={src}:{sp} dst={dst}:{dp}"))
        if rule == "BR-DLP-07":
            f = failed.get(sp) or retry.get(sp)
            if sp in failed:
                lines.append((f["t_fail"] + 0.003, f"tls-inspect rule=BR-DLP-07 profile=strict-dlp src={src}:{sp} "
                              f"dst={dst}:{dp} hello=incomplete have=1448 need={f['hello_len']}"))
                lines.append((f["t_fail"] + 0.004, f"flow-drop rule=BR-DLP-07 reason=on-incomplete-hello "
                              f"src={src}:{sp} dst={dst}:{dp} silent=yes"))
            else:
                lines.append((f["t_retry"] + 0.003, f"tls-inspect rule=BR-DLP-07 profile=strict-dlp src={src}:{sp} "
                              f"dst={dst}:{dp} hello=complete sni=counting.{CFG['domain']} verdict=pass"))
    for _ in range(140):
        t = t0 + rng.uniform(0, CFG["capture_hours"] * 3600)
        src = "%d.%d.%d.%d" % (rng.choice([45, 80, 185, 193, 162]), rng.randint(1, 254), rng.randint(1, 254), rng.randint(1, 254))
        dp = rng.choice([23, 3389, 445, 8080, 5900, 1433, 22, 443])
        dst = "198.51.100.%d" % rng.randint(1, 60)
        rule = "EDGE-GEO-03" if rng.u32() % 3 == 0 else "EDGE-DENY-99"
        lines.append((t, f"flow-drop rule={rule} reason=policy proto=tcp src={src}:{rng.randint(1024, 65000)} dst={dst}:{dp} silent=yes"))
    lines.append((t0 - 30, "config loaded: version 9.4.2 checksum=4e1c 0a77 commit=2026-11-30T16:02:11Z by=tcratchit"))
    log = "".join(f"{stamp(t)} ludgate gatehouse[812]: {m}\n" for t, m in sorted(lines)).encode()

    # desktop app log, branch PC local time (GMT)
    app = []
    for f in flows:
        app += [(f["t_fail"] - 0.2, "INFO  session: opening https://counting.scrooge-marley.test/"),
                (f["t_fail"], "DEBUG tls: offering groups X25519MLKEM768:x25519:secp256r1, key shares X25519MLKEM768,x25519"),
                (f["t_fail"] + 10.0, "WARN  tls: handshake timed out after 10000 ms"),
                (f["t_fail"] + 10.01, "INFO  tls: retrying in compatibility mode (legacy group set)"),
                (f["t_retry"], "DEBUG tls: offering groups x25519:secp256r1, key shares x25519"),
                (f["t_retry"] + 0.09, "INFO  tls: connected TLSv1.3 TLS_AES_128_GCM_SHA256 group=x25519"),
                (f["t_retry"] + 0.4, "INFO  session: ready")]
    applog = "".join(time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t)) + ".%03d " % int((t % 1) * 1000) + m + "\n"
                     for t, m in sorted(app)).encode()

    tmp = os.path.join(ROOT, "challenges", ".s2")
    os.makedirs(tmp, exist_ok=True)
    blobs = {}
    for name, p in (("branch", branch), ("dc", dc)):
        path = os.path.join(tmp, name)
        p.save(path)
        blobs[name] = open(path, "rb").read()
        os.remove(path)
    os.rmdir(tmp)
    rd = lambda n: open(os.path.join(TEXT, n), "rb").read()
    files = [("broken-hybrid/README.txt", rd("stage2_README.txt")),
             ("broken-hybrid/ticket-SM-4471.txt", rd("stage2_ticket.txt")),
             ("broken-hybrid/taps/camden-town_lan_2026-12-24.pcap", blobs["branch"]),
             ("broken-hybrid/taps/dc-core_2026-12-24.pcap", blobs["dc"]),
             ("broken-hybrid/ludgate/gatehouse.conf", rd("stage2_gatehouse.conf")),
             ("broken-hybrid/ludgate/gatehouse.log", log),
             ("broken-hybrid/camden-pc/CountingHouseDesktop.ini", rd("stage2_app.ini")),
             ("broken-hybrid/camden-pc/CountingHouseDesktop.log", applog)]
    out = os.path.join(ROOT, "challenges", "stage2_broken-hybrid.tar.gz")
    return out, targz(out, files), {"branch_flows": flows}


if __name__ == "__main__":
    out, h, t = build()
    print(out, h)
    for f in t["branch_flows"]:
        print(f)
