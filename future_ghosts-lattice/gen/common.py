"""Shared helpers for the Future track (The Ghost's Lattice).

Everything here is deterministic: the same labels give the same bytes.
"""
import gzip, hashlib, hmac, io, json, os, struct, tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(HERE, "config.json")))


# ---------------------------------------------------------------- randomness
class DRBG:
    """SHA-256 counter-mode byte stream keyed by the config seed and a label."""

    def __init__(self, label):
        self.key = hashlib.sha256((CFG["seed"] + "/" + label).encode()).digest()
        self.ctr = 0
        self.buf = b""

    def bytes(self, n):
        while len(self.buf) < n:
            self.buf += hashlib.sha256(self.key + self.ctr.to_bytes(8, "big")).digest()
            self.ctr += 1
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def u32(self):
        return int.from_bytes(self.bytes(4), "big")

    def randint(self, a, b):
        span = b - a + 1
        return a + self.u32() % span

    def uniform(self, a, b):
        return a + (b - a) * self.u32() / 2**32

    def choice(self, seq):
        return seq[self.u32() % len(seq)]

    def nonzero(self, n):
        out = b""
        while len(out) < n:
            out += bytes(x for x in self.bytes(n) if x)
        return out[:n]


# ---------------------------------------------------------------- byte helpers
def u8(x): return struct.pack(">B", x)
def u16(x): return struct.pack(">H", x)
def u24(x): return struct.pack(">I", x)[1:]
def u32(x): return struct.pack(">I", x)
def v8(b): return u8(len(b)) + b
def v16(b): return u16(len(b)) + b
def v24(b): return u24(len(b)) + b
def sstr(b): return u32(len(b)) + (b.encode() if isinstance(b, str) else b)


def checksum(data):
    if len(data) % 2:
        data += b"\0"
    s = sum(struct.unpack(">%dH" % (len(data) // 2), data))
    while s >> 16:
        s = (s & 0xFFFF) + (s >> 16)
    return (~s) & 0xFFFF


def ip2b(ip):
    return bytes(int(x) for x in ip.split("."))


# ---------------------------------------------------------------- pcap writer
class Pcap:
    """Classic libpcap, Ethernet link type. Packets are sorted by time on save."""

    def __init__(self):
        self.pkts = []
        self.ipid = 0x1000

    def add(self, t, src, dst, proto, l4, ttl=58):
        self.ipid = (self.ipid + 1) & 0xFFFF
        hdr = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(l4), self.ipid, 0x4000,
                          ttl, proto, 0, ip2b(src), ip2b(dst))
        hdr = hdr[:10] + u16(checksum(hdr)) + hdr[12:]
        eth = bytes.fromhex("00163e5a0001") + bytes.fromhex("00163e5a0002") + b"\x08\x00"
        self.pkts.append((t, len(self.pkts), eth + hdr + l4))

    def save(self, path):
        out = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
        for t, _, frame in sorted(self.pkts):
            sec = int(t)
            usec = int(round((t - sec) * 1e6))
            if usec == 1000000:
                sec, usec = sec + 1, 0
            out += struct.pack("<IIII", sec, usec, len(frame), len(frame)) + frame
        with open(path, "wb") as f:
            f.write(out)


def l4_checksum(src, dst, proto, seg):
    pseudo = ip2b(src) + ip2b(dst) + b"\0" + u8(proto) + u16(len(seg))
    return checksum(pseudo + seg)


class TCP:
    """One TCP connection. c2s()/s2c() send data, segmented at the MSS."""

    MSS = 1448

    def __init__(self, pcap, rng, cli, cport, srv, sport, t, rtt=0.03, ttl_c=52, ttl_s=60):
        self.p, self.r = pcap, rng
        self.ep = {"c": (cli, cport, ttl_c), "s": (srv, sport, ttl_s)}
        self.seq = {"c": rng.u32(), "s": rng.u32()}
        self.t, self.rtt = t, rtt

    def _seg(self, d, flags, data=b"", seq=None, ack=True, opts=b""):
        src, sp, ttl = self.ep[d]
        o = "s" if d == "c" else "c"
        dst, dp, _ = self.ep[o]
        s = self.seq[d] if seq is None else seq
        a = self.seq[o] if ack else 0
        off = (20 + len(opts)) // 4
        seg = struct.pack(">HHIIBBHHH", sp, dp, s, a, off << 4, flags, 64240, 0, 0) + opts + data
        c = l4_checksum(src, dst, 6, seg)
        seg = seg[:16] + u16(c) + seg[18:]
        self.p.add(self.t, src, dst, 6, seg, ttl)

    def tick(self, k=1.0):
        self.t += self.rtt / 2 * k * self.r.uniform(0.85, 1.15)

    def open(self):
        mss = b"\x02\x04" + u16(1460) + b"\x01\x01\x04\x02"
        self._seg("c", 0x02, ack=False, opts=mss); self.seq["c"] += 1; self.tick()
        self._seg("s", 0x12, opts=mss); self.seq["s"] += 1; self.tick()
        self._seg("c", 0x10); self.tick(0.1)
        return self

    def send(self, d, data, think=0.0, drop_after=None):
        """Send data from d ('c' or 's'). drop_after=k records only the first k
        segments (the rest are lost before reaching the far side)."""
        self.t += think
        segs = [data[i:i + self.MSS] for i in range(0, len(data), self.MSS)] or [b""]
        for i, chunk in enumerate(segs):
            self._seg(d, 0x18 if i == len(segs) - 1 else 0x10, chunk)
            self.seq[d] += len(chunk)
            self.t += 0.0004
        self.tick()
        o = "s" if d == "c" else "c"
        self._seg(o, 0x10)
        self.tick(0.05)

    def c2s_tail_lost(self, data, think=0.0, timeout=10.0):
        """Client sends data. Every segment after the first is dropped further
        along the path: the server ACKs only the first, the client retransmits
        with backoff, then gives up with a RST."""
        self.t += think
        segs = [data[i:i + self.MSS] for i in range(0, len(data), self.MSS)]
        base = self.seq["c"]
        offs = [sum(len(s) for s in segs[:i]) for i in range(len(segs))]
        for i, chunk in enumerate(segs):
            self._seg("c", 0x18 if i == len(segs) - 1 else 0x10, chunk, seq=base + offs[i])
            self.t += 0.0004
        self.seq["c"] = base + len(segs[0])
        self.tick()
        self._seg("s", 0x10)
        start, rto = self.t, 1.0
        while self.t - start + rto < timeout:
            self.t += rto
            for i, chunk in enumerate(segs[1:], 1):
                self._seg("c", 0x18 if i == len(segs) - 1 else 0x10, chunk, seq=base + offs[i])
            rto *= 2
        self.t = start + timeout
        self.seq["c"] = base + len(data)
        self.rst("c")

    def c2s(self, data, think=0.0): self.send("c", data, think)
    def s2c(self, data, think=0.0): self.send("s", data, think)

    def close(self, who="c"):
        o = "s" if who == "c" else "c"
        self._seg(who, 0x11); self.seq[who] += 1; self.tick()
        self._seg(o, 0x11); self.seq[o] += 1; self.tick()
        self._seg(who, 0x10)

    def rst(self, who="c"):
        self._seg(who, 0x14)


def udp(pcap, t, src, sport, dst, dport, data, ttl=58):
    seg = struct.pack(">HHHH", sport, dport, 8 + len(data), 0) + data
    seg = seg[:6] + u16(l4_checksum(src, dst, 17, seg)) + seg[8:]
    pcap.add(t, src, dst, 17, seg, ttl)


def dns_exchange(pcap, rng, t, cli, resolver, name, addr):
    tid = rng.u32() & 0xFFFF
    sport = rng.randint(32768, 60999)
    qname = b"".join(v8(x.encode()) for x in name.split(".")) + b"\0"
    q = u16(tid) + u16(0x0100) + u16(1) + u16(0) * 3 + qname + u16(1) + u16(1)
    a = (u16(tid) + u16(0x8180) + u16(1) + u16(1) + u16(0) * 2 + qname + u16(1) + u16(1)
         + u16(0xC00C) + u16(1) + u16(1) + u32(300) + u16(4) + ip2b(addr))
    udp(pcap, t, cli, sport, resolver, 53, q)
    udp(pcap, t + rng.uniform(0.004, 0.02), resolver, 53, cli, sport, a)


# ---------------------------------------------------------------- TLS records
TLS_GROUPS = {
    "secp256r1": 0x0017, "secp384r1": 0x0018, "x25519": 0x001D,
    "SecP256r1MLKEM768": 0x11EB, "X25519MLKEM768": 0x11EC, "SecP384r1MLKEM1024": 0x11ED,
    "MLKEM768": 0x0201, "MLKEM1024": 0x0202,
}
HRR_RANDOM = bytes.fromhex("CF21AD74E59A6111BE1D8C021E65B891C2A211167ABB8C5E079E09E2C8A8339C")
SIGALGS_13 = [0x0403, 0x0804, 0x0401, 0x0503, 0x0805, 0x0501, 0x0806, 0x0601]
SIGALGS_PQ = [0x0905, 0x0904, 0x0906] + SIGALGS_13  # mldsa65, mldsa44, mldsa87


def record(ctype, body, ver=0x0303):
    return u8(ctype) + u16(ver) + v16(body)


def hs(htype, body):
    return u8(htype) + v24(body)


def ext(etype, body):
    return u16(etype) + v16(body)


def ext_sni(name):
    return ext(0, v16(u8(0) + v16(name.encode())))


def ext_groups(groups):
    return ext(10, v16(b"".join(u16(TLS_GROUPS[g]) for g in groups)))


def ext_sigalgs(algs):
    return ext(13, v16(b"".join(u16(a) for a in algs)))


def ext_alpn(protos):
    return ext(16, v16(b"".join(v8(p.encode()) for p in protos)))


def mlkem_ek(rng, k):
    """A well-formed ML-KEM encapsulation key: 256k coefficients < 3329 packed
    as 12-bit values, then a 32-byte seed."""
    out = bytearray()
    for _ in range(128 * k):
        a, b = (rng.u32() % 3329), (rng.u32() % 3329)
        out += bytes([a & 0xFF, (a >> 8) | ((b & 0xF) << 4), b >> 4])
    return bytes(out) + rng.bytes(32)


def ecdh_point(rng, curve):
    from cryptography.hazmat.primitives.asymmetric import ec, x25519
    from cryptography.hazmat.primitives import serialization as ser
    if curve == "x25519":
        k = x25519.X25519PrivateKey.from_private_bytes(rng.bytes(32))
        return k.public_key().public_bytes(ser.Encoding.Raw, ser.PublicFormat.Raw)
    c = {"secp256r1": ec.SECP256R1(), "secp384r1": ec.SECP384R1()}[curve]
    n = 2**256 if curve == "secp256r1" else 2**384
    k = ec.derive_private_key(int.from_bytes(rng.bytes(48), "big") % (n // 2) + 1, c)
    return k.public_key().public_bytes(ser.Encoding.X962, ser.PublicFormat.UncompressedPoint)


def key_share(rng, group, side):
    """Client share or server share bytes for a TLS 1.3 group."""
    if group in ("x25519", "secp256r1", "secp384r1"):
        return ecdh_point(rng, group)
    if group == "X25519MLKEM768":
        return (mlkem_ek(rng, 3) if side == "c" else rng.bytes(1088)) + ecdh_point(rng, "x25519")
    if group == "SecP256r1MLKEM768":
        return ecdh_point(rng, "secp256r1") + (mlkem_ek(rng, 3) if side == "c" else rng.bytes(1088))
    if group == "MLKEM1024":
        return mlkem_ek(rng, 4) if side == "c" else rng.bytes(1568)
    raise ValueError(group)


def client_hello13(rng, sni, groups, shares, sigalgs=SIGALGS_13, alpn=("h2", "http/1.1")):
    exts = (ext_sni(sni) + ext(23, b"") + ext(0xFF01, b"\0") + ext_groups(groups)
            + ext(11, v8(b"\0")) + ext(35, b"") + ext_alpn(alpn) + ext(5, b"\x01\0\0\0\0")
            + ext_sigalgs(sigalgs) + ext(18, b"")
            + ext(51, v16(b"".join(u16(TLS_GROUPS[g]) + v16(key_share(rng, g, "c")) for g in shares)))
            + ext(45, v8(b"\x01")) + ext(43, v8(u16(0x0304) + u16(0x0303))) + ext(27, v8(u16(2))))
    suites = [0x1301, 0x1303, 0x1302, 0xC02B, 0xC02F, 0xCCA9, 0xCCA8, 0xC02C, 0xC030]
    body = (u16(0x0303) + rng.bytes(32) + v8(rng.bytes(32)) + v16(b"".join(u16(s) for s in suites))
            + v8(b"\0") + v16(exts))
    return hs(1, body)


def server_hello13(rng, sid, group, hrr=False):
    ks = u16(TLS_GROUPS[group]) if hrr else u16(TLS_GROUPS[group]) + v16(key_share(rng, group, "s"))
    exts = ext(43, u16(0x0304)) + ext(51, ks)
    rnd = HRR_RANDOM if hrr else rng.bytes(32)
    return hs(2, u16(0x0303) + rnd + v8(sid) + u16(0x1301) + u8(0) + v16(exts))


def sid_of(ch):
    return ch[4 + 2 + 32 + 1: 4 + 2 + 32 + 1 + ch[4 + 2 + 32]]


def tls13_session(tcp, rng, sni, groups, shares, server_group, hrr_to=None, sigalgs=SIGALGS_13,
                  app=((380, 2400), (450, 9000))):
    """Plaintext-correct TLS 1.3 handshake with opaque encrypted records after it."""
    ch = client_hello13(rng, sni, groups, shares, sigalgs)
    tcp.c2s(record(22, ch, 0x0301), think=0.002)
    if hrr_to:
        tcp.s2c(record(22, server_hello13(rng, sid_of(ch), hrr_to, hrr=True)) + record(20, b"\x01"), 0.002)
        ch2 = client_hello13(rng, sni, groups, [hrr_to], sigalgs)
        ch2 = ch2[:4 + 2 + 32] + v8(sid_of(ch)) + ch2[4 + 2 + 32 + 33:]
        tcp.c2s(record(20, b"\x01") + record(22, ch2), 0.001)
        server_group = hrr_to
    sh = server_hello13(rng, sid_of(ch), server_group)
    flight = record(20, b"\x01") + record(23, rng.bytes(rng.randint(2100, 3900)))
    tcp.s2c(record(22, sh) + flight, 0.003)
    tcp.c2s((b"" if hrr_to else record(20, b"\x01")) + record(23, rng.bytes(53)), 0.001)
    for req, resp in app:
        tcp.c2s(record(23, rng.bytes(rng.randint(req // 2, req))), rng.uniform(0.05, 1.5))
        body = rng.bytes(rng.randint(resp // 2, resp))
        tcp.s2c(b"".join(record(23, body[i:i + 16401]) for i in range(0, len(body), 16401)), 0.02)


# ---------------------------------------------------------------- SSH
def ssh_packet(rng, payload):
    pad = 8 - (5 + len(payload)) % 8
    if pad < 4:
        pad += 8
    return u32(1 + len(payload) + pad) + u8(pad) + payload + rng.bytes(pad)


def namelist(items):
    return sstr(",".join(items))


SSH_HOSTKEY = ["ssh-ed25519", "ecdsa-sha2-nistp256", "rsa-sha2-512", "rsa-sha2-256"]
SSH_CIPHERS = ["chacha20-poly1305@openssh.com", "aes128-ctr", "aes192-ctr", "aes256-ctr",
               "aes128-gcm@openssh.com", "aes256-gcm@openssh.com"]
SSH_MACS = ["umac-64-etm@openssh.com", "umac-128-etm@openssh.com", "hmac-sha2-256-etm@openssh.com",
            "hmac-sha2-512-etm@openssh.com", "hmac-sha1-etm@openssh.com", "umac-64@openssh.com",
            "umac-128@openssh.com", "hmac-sha2-256", "hmac-sha2-512", "hmac-sha1"]


def kexinit(rng, kex, comp=("none", "zlib@openssh.com")):
    return (u8(20) + rng.bytes(16) + namelist(kex) + namelist(SSH_HOSTKEY)
            + namelist(SSH_CIPHERS) * 2 + namelist(SSH_MACS) * 2 + namelist(comp) * 2
            + namelist([]) * 2 + u8(0) + u32(0))


SSH_KEX_SIZES = {  # client public value, server reply value
    "curve25519-sha256": (32, 32),
    "sntrup761x25519-sha512@openssh.com": (1190, 1071),
    "sntrup761x25519-sha512": (1190, 1071),
    "mlkem768x25519-sha256": (1216, 1120),
}


def ssh_negotiate(client_kex, server_kex):
    for k in client_kex:
        if k in server_kex and not k.startswith(("ext-info", "kex-strict")):
            return k
    raise ValueError("no common kex")


def ssh_session(tcp, rng, client_ver, server_ver, client_kex, server_kex, traffic=(6, 40)):
    kex = ssh_negotiate(client_kex, server_kex)
    cs, ss = SSH_KEX_SIZES[kex]
    tcp.s2c((server_ver + "\r\n").encode(), 0.002)
    tcp.c2s((client_ver + "\r\n").encode(), 0.002)
    tcp.c2s(ssh_packet(rng, kexinit(rng, client_kex)), 0.001)
    tcp.s2c(ssh_packet(rng, kexinit(rng, server_kex)), 0.001)
    tcp.c2s(ssh_packet(rng, u8(30) + sstr(rng.bytes(cs))), 0.002)
    hostkey = sstr("ssh-ed25519") + sstr(rng.bytes(32))
    sig = sstr("ssh-ed25519") + sstr(rng.bytes(64))
    tcp.s2c(ssh_packet(rng, u8(31) + sstr(hostkey) + sstr(rng.bytes(ss)) + sstr(sig))
            + ssh_packet(rng, u8(21)), 0.004)
    tcp.c2s(ssh_packet(rng, u8(21)), 0.001)
    for _ in range(rng.randint(*traffic)):
        d = rng.choice("ccs")
        n = rng.randint(36, 220) if d == "c" else rng.randint(36, 1400)
        tcp.send(d, rng.bytes(n - n % 4 + 4 + 16), rng.uniform(0.02, 0.9))
    return kex


# ---------------------------------------------------------------- RSA with safe primes
def safe_prime(rng, bits):
    import gmpy2
    small = [p for p in range(3, 2000) if all(p % d for d in range(2, int(p ** 0.5) + 1))]
    x = int.from_bytes(rng.bytes(bits // 8), "big") | (1 << (bits - 2)) | 1
    x >>= 1  # p' has bits-1 bits
    x |= 1 << (bits - 2)
    if x % 2 == 0:
        x += 1
    while True:
        ok = True
        for p in small:
            r = x % p
            if r == 0 or (2 * r + 1) % p == 0:
                ok = False
                break
        if ok and gmpy2.is_prime(x, 30) and gmpy2.is_prime(2 * x + 1, 30):
            return 2 * x + 1
        x += 2


def ledger_rsa():
    """RSA-2048 for the ledger service. p and q are safe primes so the stage 3
    oracle can compute multiplicative orders. Cached because the search is slow."""
    cache = os.path.join(HERE, ".cache", "ledger_rsa.json")
    if os.path.exists(cache):
        d = json.load(open(cache))
        if d.get("seed") == CFG["seed"]:
            return d["p"], d["q"]
    rng = DRBG("ledger-rsa")
    p = safe_prime(rng, 1024)
    q = safe_prime(rng, 1024)
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    json.dump({"seed": CFG["seed"], "p": p, "q": q}, open(cache, "w"))
    return p, q


def rsa_private_key(p, q, e=65537):
    from cryptography.hazmat.primitives.asymmetric import rsa
    n = p * q
    d = pow(e, -1, (p - 1) * (q - 1))
    nums = rsa.RSAPrivateNumbers(p, q, d, d % (p - 1), d % (q - 1), pow(q, -1, p),
                                 rsa.RSAPublicNumbers(e, n))
    return nums.private_key()


# ---------------------------------------------------------------- TLS 1.2, real crypto
def p_sha256(secret, seed, n):
    out, a = b"", seed
    while len(out) < n:
        a = hmac.new(secret, a, hashlib.sha256).digest()
        out += hmac.new(secret, a + seed, hashlib.sha256).digest()
    return out[:n]


def prf(secret, label, seed, n):
    return p_sha256(secret, label + seed, n)


class GCMWriter:
    def __init__(self, key, salt):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        self.aead, self.salt, self.seq = AESGCM(key), salt, 0

    def seal(self, ctype, plain):
        explicit = self.seq.to_bytes(8, "big")
        aad = explicit + u8(ctype) + u16(0x0303) + u16(len(plain))
        ct = self.aead.encrypt(self.salt + explicit, plain, aad)
        self.seq += 1
        return record(ctype, explicit + ct)


def tls12_rsa_session(tcp, rng, sni, cert_der, ca_der, n, e, exchanges):
    """TLS 1.2 with TLS_RSA_WITH_AES_128_GCM_SHA256. Decryptable with the RSA key.
    exchanges: list of (request bytes, response bytes)."""
    cr, sr = rng.bytes(32), rng.bytes(32)
    suites = [0xC02F, 0xC02B, 0xC030, 0xC02C, 0x009C, 0x009D, 0x002F, 0x0035]
    exts = (ext_sni(sni) + ext(0xFF01, b"\0") + ext(10, v16(u16(0x1D) + u16(0x17) + u16(0x18)))
            + ext(11, v8(b"\0")) + ext_sigalgs([0x0401, 0x0501, 0x0601, 0x0403, 0x0503]))
    ch = hs(1, u16(0x0303) + cr + v8(b"") + v16(b"".join(u16(s) for s in suites)) + v8(b"\0") + v16(exts))
    sid = rng.bytes(32)
    sh = hs(2, u16(0x0303) + sr + v8(sid) + u16(0x009C) + u8(0) + v16(ext(0xFF01, b"\0")))
    cert = hs(11, v24(v24(cert_der) + v24(ca_der)))
    shd = hs(14, b"")
    pms = u16(0x0303) + rng.bytes(46)
    klen = (n.bit_length() + 7) // 8
    em = b"\x00\x02" + rng.nonzero(klen - 3 - len(pms)) + b"\x00" + pms
    cke = hs(16, v16(pow(int.from_bytes(em, "big"), e, n).to_bytes(klen, "big")))
    ms = prf(pms, b"master secret", cr + sr, 48)
    kb = prf(ms, b"key expansion", sr + cr, 40)
    cw, sw = GCMWriter(kb[0:16], kb[32:36]), GCMWriter(kb[16:32], kb[36:40])
    transcript = ch + sh + cert + shd + cke
    cfin = hs(20, prf(ms, b"client finished", hashlib.sha256(transcript).digest(), 12))
    sfin = hs(20, prf(ms, b"server finished", hashlib.sha256(transcript + cfin).digest(), 12))
    tcp.c2s(record(22, ch, 0x0301), 0.002)
    tcp.s2c(record(22, sh + cert + shd), 0.004)
    tcp.c2s(record(22, cke) + record(20, b"\x01") + cw.seal(22, cfin), 0.003)
    tcp.s2c(record(20, b"\x01") + sw.seal(22, sfin), 0.002)
    for req, resp in exchanges:
        tcp.c2s(cw.seal(23, req), rng.uniform(0.05, 0.4))
        tcp.s2c(b"".join(sw.seal(23, resp[i:i + 16384]) for i in range(0, len(resp), 16384)), 0.03)
    tcp.c2s(cw.seal(21, b"\x01\x00"), 0.2)
    return ms


# ---------------------------------------------------------------- packaging
def targz(path, files):
    """files: list of (name inside archive, bytes). Fixed metadata, so stable hashes."""
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for name, data in files:
            ti = tarfile.TarInfo(name)
            ti.size, ti.mtime, ti.mode = len(data), CFG["archive_mtime"], 0o644
            ti.uname = ti.gname = ""
            tf.addfile(ti, io.BytesIO(data))
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, compresslevel=9) as g:
        g.write(bio.getvalue())
    with open(path, "wb") as f:
        f.write(raw.getvalue())
    return hashlib.sha256(raw.getvalue()).hexdigest()
