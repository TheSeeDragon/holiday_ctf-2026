"""The ghost's verdict (stage 6 judge). Players connect from Kali; the judge
tests the Redemption box from outside and prints the flag if every check
passes. One run at a time.

Config: JUDGE_TARGET (box hostname), JUDGE_INI (branch app ini, read-only
mount of the box's /srv/camden-pc), JUDGE_FLAG (file), JUDGE_PORT (1845).
"""
import asyncio, configparser, os, stat, sys, time

sys.path.insert(0, os.environ.get("REDEMPTION_LIB", "/usr/local/lib/redemption"))
from tlsprobe import handshake

TARGET = os.environ.get("JUDGE_TARGET", "box")
INI = os.environ.get("JUDGE_INI", "/srv/camden-pc/CountingHouseDesktop.ini")
FLAG = open(os.environ.get("JUDGE_FLAG", "/opt/judge/flag.txt")).read().strip()
PORT = int(os.environ.get("JUDGE_PORT", "1845"))
PUBLIC, BRANCH = 7000, 7040
CN = "counting.scrooge-marley.test"
CLASSICAL = "*x25519:secp256r1:secp384r1"
lock = asyncio.Lock()


def read_player_file(path, limit=65536):
    """Players are root on the box and own this file. Refuse symlinks and
    anything that isn't a small regular file, so it can't point at our flag."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > limit:
            raise ValueError("not a small regular file")
        return os.read(fd, limit).decode("utf-8", "replace")
    finally:
        os.close(fd)


def checks():
    """Yield (passed, label, detail) for each check, in order."""
    ok, g, d = handshake(TARGET, PUBLIC, "*X25519MLKEM768", timeout=6)
    yield ok and g == "X25519MLKEM768" and CN in d, "A customer offering only X25519MLKEM768 connects", f"{d} group={g}" if ok else d
    ok, g, d = handshake(TARGET, PUBLIC, CLASSICAL, timeout=6)
    yield not ok, "A client offering only classical groups is refused", f"it connected with {g}" if ok else d
    ok, g, d = handshake(TARGET, PUBLIC, "*X25519MLKEM768:*x25519:secp256r1", tls="1.2", timeout=6)
    yield not ok, "A TLS 1.2 client is refused", f"it connected: {d}" if ok else d
    ok, g, d = handshake(TARGET, BRANCH, "*X25519MLKEM768:*x25519:secp256r1", timeout=6)
    yield ok and g == "X25519MLKEM768", "The branch gets a hybrid handshake through ludgate (two key shares, a ClientHello bigger than one segment)", f"{d} group={g}" if ok else d
    ini = configparser.ConfigParser(inline_comment_prefixes=(";",))
    try:
        ini.read_string(read_player_file(INI))
        t = ini["tls"]
        fb = t.getboolean("legacy_groups_on_timeout", fallback=True)
        shares = set(t.get("key_shares", "").split(":"))
        groups = ":".join(("*" + x if x in shares else x) for x in t["groups"].split(":"))
    except (KeyError, ValueError, OSError, configparser.Error) as e:
        # never echo file contents: players control this file
        yield False, "The branch app config reads cleanly", type(e).__name__ + ": check [tls] in CountingHouseDesktop.ini"
        return
    yield not fb, "The branch app no longer falls back to classical groups on a timeout", \
        "legacy_groups_on_timeout is still on" if fb else "legacy_groups_on_timeout = false"
    ok, g, d = handshake(TARGET, BRANCH, groups, timeout=6)
    yield ok and g == "X25519MLKEM768", "The branch app, as configured, connects with X25519MLKEM768", f"{d} group={g}" if ok else d


async def handle(reader, writer):
    peer = writer.get_extra_info("peername")
    w = lambda s: writer.write(s.encode())
    w("Christmas morning. The ghost is gone, but someone is still checking.\n\n")
    if lock.locked():
        w("Another check is running for your team. Try again in a minute.\n")
        await writer.drain(); writer.close(); return
    async with lock:
        results = []
        gen = checks()
        loop = asyncio.get_running_loop()
        while True:
            item = await loop.run_in_executor(None, lambda: next(gen, None))
            if item is None:
                break
            passed, label, detail = item
            results.append(passed)
            w(f"  [{'PASS' if passed else 'FAIL'}] {label}\n         {detail}\n")
            await writer.drain()
        if results and all(results):
            w("\nI am not the man I was. The firm is safe from Old Joe's machine.\n" + FLAG + "\n")
        else:
            w(f"\n{results.count(True)} of {len(results)} checks pass. It is not too late. Try again.\n")
        await writer.drain()
    writer.close()
    print(f"{time.strftime('%H:%M:%S')} {peer} {results.count(True)}/{len(results)}", file=sys.stderr, flush=True)


async def main():
    srv = await asyncio.start_server(handle, "0.0.0.0", PORT)
    print(f"judge on {PORT}, target {TARGET}", file=sys.stderr, flush=True)
    async with srv:
        await srv.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
