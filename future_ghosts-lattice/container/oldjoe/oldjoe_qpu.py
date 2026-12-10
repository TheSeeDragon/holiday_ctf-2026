"""Old Joe's quantum shop: a stand-in for the quantum half of Shor's algorithm.

The service knows the factors of one RSA modulus (the ledger key). For a base a
it computes the order r of a mod N and returns what a perfect period-finding
run would read from a 2m-qubit first register: y = round(k * 2^m / r) for a
random k in [0, r). Like a real run, some readings are useless: about one run
in eight returns noise. Everything else is the player's job.

Config: OLDJOE_SECRETS (JSON with p and q), OLDJOE_PORT (default 1843).
No third-party packages. One asyncio task per connection.
"""
import asyncio, json, math, os, secrets, sys, time

SECRETS = json.load(open(os.environ.get("OLDJOE_SECRETS", "/srv/oldjoe/secrets.json")))
P, Q = SECRETS["p"], SECRETS["q"]
N = P * Q
M = 2 * N.bit_length()            # register size in qubits, 2^M >= N^2
PORT = int(os.environ.get("OLDJOE_PORT", "1843"))
MAX_RUNS = 64                     # measurements per connection
MAX_CONN = 32                     # connections at once
IDLE = 600                        # seconds
NOISE = 0.125                     # share of runs that return a useless reading
active = 0

BANNER = f"""\
OLD JOE'S. RAG, BONE AND QUBITS. CORNHILL, 2035.
{M} logical qubits. Period finding by the run. No questions asked.

The machine is tuned for one lot only. Tell it the modulus first.
  N <number>   tune to a modulus (decimal, or hex with 0x)
  a <number>   run period finding on f(x) = a^x mod N, read the first register
  help         this text
  quit         leave the shop
You get {MAX_RUNS} runs per visit. Come back for more.
"""


def order_mod_safe_prime(a, p):
    """Order of a mod p for a safe prime p = 2p' + 1: one of 1, 2, p', 2p'."""
    pp = (p - 1) // 2
    for d in (1, 2, pp, 2 * pp):
        if pow(a, d, p) == 1:
            return d
    raise ValueError("not a safe prime")


def order(a):
    rp, rq = order_mod_safe_prime(a % P, P), order_mod_safe_prime(a % Q, Q)
    return rp * rq // math.gcd(rp, rq)


def measure(a):
    if secrets.randbelow(1000) < NOISE * 1000:
        return secrets.randbelow(1 << M)
    r = order(a)
    k = secrets.randbelow(r)
    return (k * (1 << M) + r // 2) // r


def parse_int(s):
    s = s.strip()
    if len(s) > 2000:
        raise ValueError
    return int(s, 16) if s.lower().startswith("0x") else int(s)


async def handle(reader, writer):
    global active
    if active >= MAX_CONN:
        writer.write(b"The shop is full. Come back later.\n")
        await writer.drain(); writer.close(); return
    active += 1
    tuned, runs = False, 0
    peer = writer.get_extra_info("peername")
    try:
        writer.write(BANNER.encode() + b"> ")
        await writer.drain()
        while True:
            try:
                line = await asyncio.wait_for(reader.readline(), IDLE)
            except asyncio.TimeoutError:
                writer.write(b"\nYou've been standing there long enough.\n"); break
            if not line or len(line) > 4096:
                break
            cmd = line.decode("ascii", "replace").strip()
            if not cmd:
                writer.write(b"> "); await writer.drain(); continue
            word, _, arg = cmd.partition(" ")
            word = word.lower()
            out = ""
            if word in ("quit", "exit"):
                writer.write(b"Mind how you go.\n"); break
            elif word == "help":
                out = BANNER
            elif word == "n":
                try:
                    n = parse_int(arg)
                except ValueError:
                    out = "That's not a number I can use.\n"
                else:
                    if n == N:
                        tuned = True
                        out = f"Tuned. Lot 1843-12, the ledger key. {N.bit_length()} bits.\n"
                    else:
                        out = "The machine won't take that one. It's tuned for a key from Lot 1843-12.\n"
            elif word == "a":
                try:
                    a = parse_int(arg)
                except ValueError:
                    a = None
                if not tuned:
                    out = "Tune the machine first: N <modulus>.\n"
                elif a is None or not 1 < a < N - 1:
                    out = "The base must be a number between 2 and N-2.\n"
                elif math.gcd(a, N) != 1:
                    out = "That base shares a factor with N. You don't need my machine for that.\n"
                elif runs >= MAX_RUNS:
                    out = "That's all the runs for this visit. Reconnect for more.\n"
                else:
                    runs += 1
                    y = await asyncio.get_running_loop().run_in_executor(None, measure, a)
                    out = f"run {runs}/{MAX_RUNS}  register {M} qubits  reading y = {y}\n"
            else:
                out = "Old Joe doesn't follow. Try help.\n"
            writer.write(out.encode() + b"> ")
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    finally:
        active -= 1
        print(f"{time.strftime('%H:%M:%S')} {peer} runs={runs}", file=sys.stderr, flush=True)
        try:
            writer.close()
        except Exception:
            pass


async def main():
    srv = await asyncio.start_server(handle, "0.0.0.0", PORT, limit=8192)
    print(f"Old Joe's on port {PORT}, N has {N.bit_length()} bits", file=sys.stderr, flush=True)
    async with srv:
        await srv.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
