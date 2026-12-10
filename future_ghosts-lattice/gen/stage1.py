"""Stage 1, Marley's chains: Old Joe's Christmas Eve 2026 capture and S&M's own
PQC inventory. Players work out which services' traffic a future quantum
computer opens."""
import calendar, csv, io, os, time
from common import (CFG, DRBG, Pcap, TCP, dns_exchange, record, client_hello13, tls13_session,
                    ssh_session, tls12_rsa_session, targz, SIGALGS_PQ, SIGALGS_13, ROOT)
import ledger

KEX = {
    "openssh89": ["curve25519-sha256", "curve25519-sha256@libssh.org", "ecdh-sha2-nistp256",
                  "ecdh-sha2-nistp384", "ecdh-sha2-nistp521", "sntrup761x25519-sha512@openssh.com",
                  "diffie-hellman-group-exchange-sha256", "diffie-hellman-group16-sha512",
                  "diffie-hellman-group18-sha512", "diffie-hellman-group14-sha256", "ext-info-c"],
    "openssh96": ["sntrup761x25519-sha512@openssh.com", "curve25519-sha256", "curve25519-sha256@libssh.org",
                  "ecdh-sha2-nistp256", "ecdh-sha2-nistp384", "ecdh-sha2-nistp521",
                  "diffie-hellman-group-exchange-sha256", "diffie-hellman-group16-sha512",
                  "diffie-hellman-group18-sha512", "diffie-hellman-group14-sha256", "ext-info-c",
                  "kex-strict-c-v00@openssh.com"],
    "openssh100": ["mlkem768x25519-sha256", "sntrup761x25519-sha512", "sntrup761x25519-sha512@openssh.com",
                   "curve25519-sha256", "curve25519-sha256@libssh.org", "ecdh-sha2-nistp256",
                   "ecdh-sha2-nistp384", "ecdh-sha2-nistp521", "diffie-hellman-group-exchange-sha256",
                   "diffie-hellman-group16-sha512", "diffie-hellman-group18-sha512",
                   "diffie-hellman-group14-sha256", "ext-info-c", "kex-strict-c-v00@openssh.com"],
}
SERVER_KEX = ["mlkem768x25519-sha256", "sntrup761x25519-sha512", "sntrup761x25519-sha512@openssh.com",
              "curve25519-sha256", "curve25519-sha256@libssh.org", "ecdh-sha2-nistp256",
              "ecdh-sha2-nistp384", "ecdh-sha2-nistp521", "diffie-hellman-group-exchange-sha256",
              "diffie-hellman-group16-sha512", "diffie-hellman-group18-sha512",
              "diffie-hellman-group14-sha256", "ext-info-s", "kex-strict-s-v00@openssh.com"]

POOLS = {"www": (10, 49), "counting": (10, 49), "api": (150, 160), "vpn": (100, 140), "bastion": (100, 140),
         "git": (100, 140), "payroll": (100, 140), "hr": (100, 140), "tills": (200, 220),
         "mail": (25, 27), "backup": (240, 240)}


def build():
    rng = DRBG("stage1")
    pc = Pcap()
    dom = CFG["domain"]
    t_start = calendar.timegm(time.strptime(CFG["capture_start"], "%Y-%m-%dT%H:%M:%SZ"))
    span = CFG["capture_hours"] * 3600
    truth = {}

    def client(host):
        lo, hi = POOLS[host]
        return "203.0.113.%d" % rng.randint(lo, hi)

    def port():
        return rng.randint(49152, 65000)

    jobs = []
    for svc in CFG["stage1"]["services"]:
        for i in range(svc["sessions"]):
            jobs.append((t_start + rng.uniform(60, span - 900), svc, i))
    jobs.sort(key=lambda j: j[0])

    for t, svc, i in jobs:
        host = svc["host"] + "." + dom
        kind = svc["kind"]
        if kind == "tls12rsa":
            cip = CFG["stage3"]["client_ip"]
        elif svc.get("branch_fallback") and i < svc["branch_fallback"]:
            cip = CFG["branch_nat"]
        else:
            cip = client(svc["host"])
        if kind != "smtp":
            dns_exchange(pc, rng, t, cip, CFG["resolver"], host, svc["ip"])
        t += 0.05
        if kind == "tls13":
            if svc.get("branch_fallback") and i < svc["branch_fallback"]:
                tcp = TCP(pc, rng, cip, port(), svc["ip"], 443, t).open()
                ch = client_hello13(rng, host, svc["groups"], svc["shares"])
                t_fail = tcp.t
                tcp.c2s_tail_lost(record(22, ch, 0x0301), 0.002, timeout=10.0)
                tcp2 = TCP(pc, rng, cip, port(), svc["ip"], 443, tcp.t + 0.35).open()
                truth.setdefault("_branch", []).append({
                    "failed_port": tcp.ep["c"][1], "retry_port": tcp2.ep["c"][1],
                    "t_fail": t_fail, "t_retry": tcp2.t, "hello_len": len(record(22, ch, 0x0301))})
                tls13_session(tcp2, rng, host, ["x25519", "secp256r1"], ["x25519"], "x25519")
                tcp2.close()
                truth.setdefault(svc["id"], set()).add("x25519")
                continue
            tcp = TCP(pc, rng, cip, port(), svc["ip"], 443, t).open()
            sig = SIGALGS_PQ if svc.get("pq_sigalgs") else SIGALGS_13
            tls13_session(tcp, rng, host, svc["groups"], svc["shares"], svc["server"],
                          hrr_to=svc.get("hrr_to"), sigalgs=sig)
            tcp.close()
            truth.setdefault(svc["id"], set()).add(svc.get("hrr_to") or svc["server"])
        elif kind == "smtp":
            tcp = TCP(pc, rng, cip, port(), svc["ip"], 25, t).open()
            tcp.s2c(f"220 {host} ESMTP Postfix (Ubuntu)\r\n".encode(), 0.01)
            tcp.c2s(f"EHLO mx{rng.randint(1, 3)}.fezziwig.test\r\n".encode(), 0.01)
            tcp.s2c((f"250-{host}\r\n250-PIPELINING\r\n250-SIZE 52428800\r\n250-STARTTLS\r\n"
                     "250-ENHANCEDSTATUSCODES\r\n250-8BITMIME\r\n250 CHUNKING\r\n").encode(), 0.005)
            tcp.c2s(b"STARTTLS\r\n", 0.002)
            tcp.s2c(b"220 2.0.0 Ready to start TLS\r\n", 0.002)
            tls13_session(tcp, rng, host, svc["groups"], svc["shares"], svc["server"],
                          app=((120, 300), (60, 200), (9000, 400), (40, 120)))
            tcp.close()
            truth.setdefault(svc["id"], set()).add(svc["server"])
        elif kind == "ssh":
            tcp = TCP(pc, rng, cip, port(), svc["ip"], 22, t).open()
            kex = ssh_session(tcp, rng, svc["client"], svc["server_ver"], KEX[svc["client_kex"]], SERVER_KEX)
            tcp.close()
            truth.setdefault(svc["id"], set()).add(kex)
        elif kind == "tls12rsa":
            leaf, ca, key = ledger.certs()
            n, e = key.public_key().public_numbers().n, key.public_key().public_numbers().e
            tcp = TCP(pc, rng, cip, port(), svc["ip"], 443, t).open()
            tls12_rsa_session(tcp, rng, host, leaf, ca, n, e, ledger.http_exchanges())
            tcp.close()
            truth.setdefault(svc["id"], set()).add("RSA key transport")

    pcap_path = os.path.join(ROOT, "challenges", ".stage1.pcap")
    os.makedirs(os.path.dirname(pcap_path), exist_ok=True)
    pc.save(pcap_path)
    pcap = open(pcap_path, "rb").read()
    os.remove(pcap_path)

    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["ID", "Host", "Port", "Service", "Key exchange (as configured)", "Certificate",
                "PQ status (self-assessed)", "Notes"])
    for s in CFG["stage1"]["services"]:
        c = s["claim"]
        w.writerow([s["id"], s["host"] + "." + dom, s["port"], c[0], c[1], c[2], c[3], c[4]])
    inv = buf.getvalue().encode()

    readme = open(os.path.join(os.path.dirname(__file__), "text", "stage1_README.txt"), "rb").read()
    files = [("harvest/README.txt", readme),
             ("harvest/oldjoe_ludgate_2026-12-24.pcap", pcap),
             ("harvest/sm_pqc_inventory_2026-12.csv", inv)]
    out = os.path.join(ROOT, "challenges", "stage1_harvest.tar.gz")
    h = targz(out, files)
    truth["_pcap"] = pc
    return out, h, truth


if __name__ == "__main__":
    out, h, truth = build()
    print(out, h)
    for k in sorted(x for x in truth if not x.startswith("_")):
        print(k, sorted(truth[k]))
