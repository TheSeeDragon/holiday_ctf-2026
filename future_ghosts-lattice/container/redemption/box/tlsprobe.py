"""One TLS handshake with OpenSSL s_client. Shared by the branch app and the judge."""
import os, re, subprocess

OPENSSL = os.environ.get("OPENSSL", "openssl")


def handshake(host, port, groups, sni="counting.scrooge-marley.test", tls="1.3", timeout=6.0):
    """Return (ok, group, detail). groups uses OpenSSL 3.5 syntax: a leading *
    on a group asks the client to send a key share for it."""
    args = [OPENSSL, "s_client", "-connect", f"{host}:{port}", "-servername", sni, "-groups", groups, "-brief"]
    args += {"1.3": ["-tls1_3"], "1.2": ["-tls1_2"], "any": []}[tls]
    try:
        p = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, None, "timed out (no answer)"
    out = p.stdout + p.stderr
    if "CONNECTION ESTABLISHED" not in out:
        err = next((l for l in out.splitlines() if "alert" in l or "error" in l.lower()), "handshake failed")
        return False, None, err.strip()[:120]
    m = re.search(r"Negotiated TLS1\.3 group: (\S+)", out) or re.search(r"(?:Peer Temp Key|Server Temp Key): (\S+?),", out)
    proto = re.search(r"Protocol version: (\S+)", out)
    cn = re.search(r"Peer certificate: (.*)", out)
    return True, m.group(1) if m else None, f"{proto.group(1) if proto else '?'} {cn.group(1) if cn else ''}".strip()
