"""Strongroom S2 update port (stage 5). One JSON line in, one answer out.

Request: {"firmware": base64, "signature": base64}
Accepts an image only if the LMS signature verifies under the firm's key,
the header is well formed and self-consistent, the image is not one of the
signed releases, and the version is newer than the installed 7.3.0.

Config: STRONGROOM_CONFIG (JSON with pub, known, latest, flag), STRONGROOM_PORT (default 1844).
"""
import asyncio, base64, binascii, hashlib, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "build")]  # image layout, then repo layout
import lms_verify

CFG = json.load(open(os.environ.get("STRONGROOM_CONFIG", "/srv/strongroom/strongroom.json")))
PUB = bytes.fromhex(CFG["pub"])
KNOWN = set(CFG["known"])
PORT = int(os.environ.get("STRONGROOM_PORT", "1844"))
MAX_LINE = 65536

OPEN = """Strongroom S2, Cornhill. Firmware {version} verified and installed.
Rebooting... time lock released... bolts withdrawn.

The door swings open on an empty vault. No gold, no deeds, no ledgers.
Only a slab of stone against the back wall, newly cut, unweathered,
waiting. You hold up the lamp and read the name on it:

                     EBENEZER SCROOGE

{flag}
"""


def vtuple(v):
    return tuple(int(x) for x in v.split("."))


def check(req):
    try:
        fw = base64.b64decode(req["firmware"], validate=True)
        sig = base64.b64decode(req["signature"], validate=True)
    except (KeyError, TypeError, binascii.Error):
        return "ERROR: send {\"firmware\": base64, \"signature\": base64} on one line.\n"
    if not lms_verify.verify(PUB, fw, sig):
        return "REJECTED: signature does not verify under the Scrooge & Marley signing key.\n"
    if hashlib.sha256(fw).hexdigest() in KNOWN:
        return "REJECTED: this image is already installed or superseded. Nothing to do.\n"
    head, sep, payload = fw.partition(b"\n---\n")
    if not sep:
        return "REJECTED: header not terminated by a line of three dashes.\n"
    try:
        lines = head.decode().split("\n")
        fields = dict(l.split(": ", 1) for l in lines[1:])
        if lines[0] != "SMVAULT-FW 1" or fields.get("model") != "Strongroom S2":
            return "REJECTED: not a Strongroom S2 image.\n"
        if int(fields["size"]) != len(payload) or fields["sha256"] != hashlib.sha256(payload).hexdigest():
            return "REJECTED: header size or sha256 does not match the payload.\n"
        if vtuple(fields["version"]) <= vtuple(CFG["latest"]):
            return f"REJECTED: version {fields['version']} is not newer than installed {CFG['latest']}.\n"
    except (UnicodeDecodeError, ValueError, KeyError):
        return "REJECTED: malformed header.\n"
    return OPEN.format(version=fields["version"], flag=CFG["flag"])


async def handle(reader, writer):
    peer = writer.get_extra_info("peername")
    try:
        line = await asyncio.wait_for(reader.readline(), 60)
        try:
            ans = check(json.loads(line))
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
            ans = "ERROR: send {\"firmware\": base64, \"signature\": base64} on one line.\n"
    except (asyncio.TimeoutError, asyncio.LimitOverrunError, ValueError):
        ans = "ERROR: request too slow or too large.\n"
    writer.write(ans.encode())
    try:
        await writer.drain()
        writer.close()
    except ConnectionError:
        pass
    print(f"{time.strftime('%H:%M:%S')} {peer} {ans.splitlines()[0][:60]}", file=sys.stderr, flush=True)


async def main():
    srv = await asyncio.start_server(handle, "0.0.0.0", PORT, limit=MAX_LINE)
    print(f"Strongroom update port on {PORT}", file=sys.stderr, flush=True)
    async with srv:
        await srv.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
