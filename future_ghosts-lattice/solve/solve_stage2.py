"""Reference solve for stage 2.

1. Find client segments that the branch tap saw and the datacentre tap never
   got. That gives the broken flows and shows the second half of a two-segment
   ClientHello going missing.
2. Look up those flows in the ludgate log: the drop line names the rule.
3. Read the app ini for the setting that retries with the legacy groups after
   a timeout, which the app log calls compatibility mode.
"""
import configparser, os, re, struct, sys, tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "challenges", "stage2_broken-hybrid.tar.gz")
tf = tarfile.open(ARCHIVE)
rd = lambda n: tf.extractfile("broken-hybrid/" + n).read()


def client_segments(pcap, server="198.51.100.13"):
    """{client port: set of client data seqs} for flows to the portal."""
    out, off = {}, 24
    while off < len(pcap):
        _, _, incl, _ = struct.unpack("<IIII", pcap[off:off + 16])
        fr = pcap[off + 16: off + 16 + incl]
        off += 16 + incl
        ip = fr[14:]
        if ip[9] != 6 or ".".join(map(str, ip[16:20])) != server:
            continue
        l4 = ip[(ip[0] & 15) * 4:]
        sp, dp, seq = struct.unpack(">HHI", l4[:8])
        if len(l4) > (l4[12] >> 4) * 4:
            out.setdefault(sp, set()).add(seq)
    return out


branch = client_segments(rd("taps/camden-town_lan_2026-12-24.pcap"))
dc = client_segments(rd("taps/dc-core_2026-12-24.pcap"))
lost = sorted(p for p in branch if branch[p] - dc.get(p, set()))
print("flows with segments lost between branch and datacentre:", lost)

rules = set()
for line in rd("ludgate/gatehouse.log").decode().splitlines():
    m = re.search(r"flow-drop rule=(\S+) .*src=\S+:(\d+) ", line)
    if m and int(m.group(2)) in lost:
        rules.add(m.group(1))
        print(" ", line)
assert len(rules) == 1
rule = rules.pop()

applog = rd("camden-pc/CountingHouseDesktop.log").decode()
assert "compatibility mode (legacy group set)" in applog
ini = configparser.ConfigParser(inline_comment_prefixes=(";",))
ini.read_string(rd("camden-pc/CountingHouseDesktop.ini").decode())
setting = next(k for k, v in ini["tls"].items() if "legacy" in k and "timeout" in k and v == "true")
flag = f"Flag{{{rule}-{setting}}}"
print(flag)
assert flag == "Flag{BR-DLP-07-legacy_groups_on_timeout}"
