#!/usr/bin/env python3
"""Send a firmware image and its LMS signature to a Strongroom S2 update port.

Usage: python3 strongroom_push.py HOST PORT FIRMWARE.fw FIRMWARE.sig
"""
import base64, json, socket, sys

if len(sys.argv) != 5:
    sys.exit(__doc__)
host, port, fw, sig = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
req = {"firmware": base64.b64encode(open(fw, "rb").read()).decode(),
       "signature": base64.b64encode(open(sig, "rb").read()).decode()}
with socket.create_connection((host, port), timeout=30) as s:
    s.sendall(json.dumps(req).encode() + b"\n")
    out = b""
    while True:
        chunk = s.recv(4096)
        if not chunk:
            break
        out += chunk
print(out.decode(errors="replace"), end="")
