"""Reference solve for stage 1. Pure Python: parses the pcap, rebuilds each TCP
stream, reads the negotiated key exchange from every TLS ServerHello and SSH
KEXINIT pair, and lists the services where at least one session used only
classical key exchange."""
import csv, io, os, struct, sys, tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "challenges", "stage1_harvest.tar.gz")
HRR = bytes.fromhex("CF21AD74E59A6111BE1D8C021E65B891C2A211167ABB8C5E079E09E2C8A8339C")
PQ_TLS = {0x11EB, 0x11EC, 0x11ED, 0x0200, 0x0201, 0x0202}
PQ_SSH = ("mlkem", "sntrup")

tf = tarfile.open(ARCHIVE)
pcap = tf.extractfile("harvest/oldjoe_ludgate_2026-12-24.pcap").read()
inv = list(csv.DictReader(io.StringIO(tf.extractfile("harvest/sm_pqc_inventory_2026-12.csv").read().decode())))
by_host = {r["Host"]: r["ID"] for r in inv}

# --- packets
streams, dns = {}, {}
off = 24
while off < len(pcap):
    _, _, incl, _ = struct.unpack("<IIII", pcap[off:off + 16])
    fr = pcap[off + 16: off + 16 + incl]
    off += 16 + incl
    ip = fr[14:]
    ihl = (ip[0] & 15) * 4
    src, dst, proto = ip[12:16], ip[16:20], ip[9]
    l4 = ip[ihl:]
    if proto == 17 and struct.unpack(">H", l4[0:2])[0] == 53:  # DNS answer
        d = l4[8:]
        i, labels = 12, []
        while d[i]:
            labels.append(d[i + 1: i + 1 + d[i]].decode()); i += 1 + d[i]
        if struct.unpack(">H", d[6:8])[0]:
            dns[".".join(map(str, d[-4:]))] = ".".join(labels)
    elif proto == 6:
        sp, dp, seq = struct.unpack(">HHI", l4[:8])
        data = l4[(l4[12] >> 4) * 4:]
        if data:
            key = (bytes(src), sp, bytes(dst), dp)
            streams.setdefault(key, {})[seq] = data


def assemble(segs):
    out, nxt = b"", None
    for s in sorted(segs):
        if nxt is None:
            nxt = s
        if s == nxt:
            out += segs[s]; nxt += len(segs[s])
    return out


def tls_handshakes(buf):
    i, hs = 0, b""
    while i + 5 <= len(buf):
        if buf[i] not in (20, 21, 22, 23):  # plaintext prefix (SMTP)
            j = buf.find(b"\x16\x03", i + 1)
            if j < 0: break
            i = j; continue
        ln = struct.unpack(">H", buf[i + 3:i + 5])[0]
        if buf[i] == 22: hs += buf[i + 5:i + 5 + ln]
        i += 5 + ln
    msgs, j = [], 0
    while j + 4 <= len(hs):
        ln = int.from_bytes(hs[j + 1:j + 4], "big")
        msgs.append((hs[j], hs[j + 4:j + 4 + ln])); j += 4 + ln
    return msgs


def sh_group(body):
    rnd = body[2:34]
    sl = body[34]
    p = 35 + sl
    suite = struct.unpack(">H", body[p:p + 2])[0]
    p += 3
    if p >= len(body):
        return rnd == HRR, None, suite
    end = p + 2 + struct.unpack(">H", body[p:p + 2])[0]; p += 2
    grp = None
    while p < end:
        t, ln = struct.unpack(">HH", body[p:p + 4])
        if t == 51: grp = struct.unpack(">H", body[p + 4:p + 6])[0]
        p += 4 + ln
    return rnd == HRR, grp, suite


def ssh_kex(buf):
    i = buf.find(b"\r\n") + 2
    ln, = struct.unpack(">I", buf[i:i + 4])
    pl = buf[i + 5: i + 4 + ln]
    return pl[21:21 + struct.unpack(">I", pl[17:21])[0]].decode().split(",")


verdict = {}
for (src, sp, dst, dp), segs in streams.items():
    if dp in (443, 25):
        cli = assemble(segs)
        srv = assemble(streams.get((dst, dp, src, sp), {}))
        host = dns.get(".".join(map(str, dst)))
        if host is None and srv.startswith(b"220 "):  # SMTP: name from the banner
            host = srv[4:].split(b" ")[0].decode()
        final = None
        for t, body in tls_handshakes(srv):
            if t == 2:
                hrr, grp, suite = sh_group(body)
                if not hrr:
                    final = grp if grp is not None else ("TLS1.2 suite 0x%04x" % suite)
        if final is None:
            continue  # handshake never completed
        safe = final in PQ_TLS
        verdict.setdefault(by_host[host], []).append((final, safe))
    elif dp == 22:
        cli = assemble(segs); srv = assemble(streams.get((dst, dp, src, sp), {}))
        ck, sk = ssh_kex(cli), ssh_kex(srv)
        kex = next(k for k in ck if k in sk and not k.startswith(("ext-info", "kex-strict")))
        host = dns[".".join(map(str, dst))]
        verdict.setdefault(by_host[host], []).append((kex, kex.startswith(PQ_SSH)))

readable = sorted(k for k, v in verdict.items() if not all(s for _, s in v))
for k in sorted(verdict):
    print(k, sorted(set(str(g) for g, _ in verdict[k])), "READABLE" if k in readable else "safe")
flag = "Flag{" + ",".join(readable) + "}"
print(flag)
assert flag == "Flag{SM-02,SM-03,SM-05,SM-07,SM-09,SM-12}", flag
