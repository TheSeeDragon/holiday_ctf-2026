"""Tiny pcap and TLS helpers shared by the reference solves. Pure Python."""
import struct


def tcp_streams(pcap):
    """Return {(src, sport, dst, dport): {seq: payload}} for every TCP segment with data."""
    streams, off = {}, 24
    while off < len(pcap):
        _, _, incl, _ = struct.unpack("<IIII", pcap[off:off + 16])
        fr = pcap[off + 16: off + 16 + incl]
        off += 16 + incl
        ip = fr[14:]
        if ip[9] != 6:
            continue
        l4 = ip[(ip[0] & 15) * 4:]
        sp, dp, seq = struct.unpack(">HHI", l4[:8])
        data = l4[(l4[12] >> 4) * 4:]
        if data:
            src = ".".join(map(str, ip[12:16])); dst = ".".join(map(str, ip[16:20]))
            streams.setdefault((src, sp, dst, dp), {})[seq] = data
    return streams


def assemble(segs):
    out, nxt = b"", None
    for s in sorted(segs):
        if nxt is None:
            nxt = s
        if s == nxt:
            out += segs[s]; nxt += len(segs[s])
    return out


def tls_records(buf):
    i, out = 0, []
    while i + 5 <= len(buf):
        ln = struct.unpack(">H", buf[i + 3:i + 5])[0]
        out.append((buf[i], buf[i + 5:i + 5 + ln]))
        i += 5 + ln
    return out


def handshakes(records):
    hs = b"".join(body for t, body in records if t == 22)
    msgs, j = [], 0
    while j + 4 <= len(hs):
        ln = int.from_bytes(hs[j + 1:j + 4], "big")
        msgs.append((hs[j], hs[j + 4:j + 4 + ln])); j += 4 + ln
    return msgs
