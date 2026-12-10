# CTFd setup: The Ghost's Lattice

Players solve on a Kali VM in their team range, with Wireshark 4.6 or later, which names the hybrid groups (X25519MLKEM768 and others). Services run on Ubuntu VM 1 in the same range.

## Track intro

The Ghost of Christmas Yet to Come does not speak. It points. On the far side of its finger is Christmas Eve, 2035, and a rag-and-bone shop where a man called Old Joe sells what dead men left behind. Lately he deals in secrets.

Resource: The Ghost's Lattice explainer page (`ghosts-lattice.html`).

## Stage 1: Marley's chains

Download `stage1_harvest.tar.gz` (SHA-256 `22a54f97583ef7c5aae13f5fe5bdfd565125ae32252a90c4ffe764d5e599e56d`).

Text:

> On Christmas Eve 2026, Old Joe tapped the Ludgate exchange and kept everything Scrooge & Marley sent. He can't read it yet. He's waiting for a machine that can.
>
> The firm's own inventory says nearly every service is quantum-safe. The traffic says otherwise.
>
> Which services' captured traffic will Old Joe be able to read once he has a quantum computer? Give their inventory IDs in ascending order, separated by commas, for example `Flag{SM-01,SM-04}`.

Flag: `Flag{SM-02,SM-03,SM-05,SM-07,SM-09,SM-12}`

Hints:

1. A harvested session is only as safe as the key exchange it negotiated. Certificates and signatures don't matter after the fact.
2. Look at what each server chose, not what the client offered. A HelloRetryRequest changes the answer.
3. One weak session is enough. Check every session to a service, not just the first.

## Stage 2: The broken hybrid

Opens after stage 1. Download `stage2_broken-hybrid.tar.gz` (SHA-256 `0f9a4afa0172b1210d1dcfc732a495301b18c8854e1146e7674be08fadae6625`).

Text:

> The portal offers a hybrid key exchange, and most customers get it. The Camden Town branch never does. Two things went wrong: something on the path broke the hybrid handshake, and something on the branch PC hid the break.
>
> Name the firewall rule that broke the handshake and the client setting that hid it: `Flag{<rule ID>-<setting name>}`.

Flag: `Flag{BR-DLP-07-legacy_groups_on_timeout}`

Hints:

1. Compare the two taps flow by flow. Which client segments leave the branch but never reach the datacentre?
2. Why does the hybrid ClientHello need two TCP segments when the classical one fits in one?
3. Rules are evaluated top to bottom. Which rule does the branch hit before the public HTTPS rule?

## Stage 3: Old Joe's quantum shop

Opens after stage 1. Download `stage3_shop.tar.gz` (SHA-256 `8dc5132b5d4e645bfe5e29d4f44ec1f93242c10716cb14ee8786676c18599358`).

Text:

> Christmas Eve, 2035. The machine came at last. Old Joe rents it by the run.
>
> One session in Lot 1843-12 used a key with no forward secrecy. Get its private key from Old Joe's machine, open the session, and read what Scrooge sent.
>
> The shop is at `<team range host>:1843`. Connect with `nc` or the client in the bundle.

Flag: `Flag{wh4t_0ld_j03_h4rv3st3d}` (in the decrypted statement)

Hints:

1. The machine does the quantum half of Shor's algorithm and nothing else. The reading y is close to k·2^m/r for some unknown k.
2. Continued fractions turn y/2^m into k/r. If the denominator doesn't satisfy a^d = 1 mod N, it may be a divisor of r. Take more readings.
3. With r even and a^(r/2) not equal to -1 mod N, gcd(a^(r/2) - 1, N) is a factor. Then load the key in Wireshark under Preferences > RSA Keys.

## Stage 4: The new lock

Opens after stage 3. Download `stage4_new-lock.tar.gz` (SHA-256 `d46940886986eef7a1ad5878bd288f0afc9cbdb5b8a1b48ee644396814e1f724`). Link the explainer page here.

Text:

> After the breach, Scrooge & Marley bought a post-quantum lock in three weeks. Same maths as ML-KEM, the contractor said, just smaller. Old Joe has the 2035 ledger archive it protects, and he doesn't even need his machine.
>
> Open the archive.

Flag: `Flag{t1ny_l4tt1c3_n0_m0urn3r5}` (in the archive)

Hints:

1. The contractor counts 5^32 secrets. An attacker doesn't guess s. They look for a short vector.
2. Write each ring product as a 16 x 16 matrix. Multiplying by X shifts the coefficients and flips the sign of the one that wraps round.
3. Put t = A·s + e (mod q) into a lattice where (e, s, 1) is a short vector, then run LLL (fpylll or Sage). Dimension 65 is plenty.

## Stage 5: The gravestone

Opens after stage 4. Download `stage5_gravestone.tar.gz` (SHA-256 `b0d95aed95c99a6dc0f91b201878fa593fdded787e95d24e40548ffda585a20a`).

Text:

> Christmas Day, 2035. The firm's vault opens only for firmware signed with its hash-based LMS key. No quantum computer can break that, the firm says, and the firm is right. It didn't need breaking.
>
> Get the Strongroom to install a new firmware image. Its update port is at `<Ubuntu VM 1 in your range>:1844`.

Flag: `Flag{th3_st4t3_d1d_n0t_p3rs1st}` (shown when the vault opens)

Hints:

1. A one-time signature is only safe if it's used one time. Read the leaf index q at the start of each signature.
2. Each LM-OTS chain can be walked forward, never back. With several signatures from the same leaf, the lowest digit on each chain is your starting point.
3. The randomizer C is part of the signature, and you choose it. Keep trying values of C until every digit of your image's hash, checksum included, is at or above your starting points.

## Stage 6: Redemption

Opens after stage 5. No download.

Text:

> "I will honour Christmas in my heart, and try to keep it all the year. I will live in the Past, the Present, and the Future."
>
> Christmas morning, 2026. Nothing the ghost showed you has happened yet. Old Joe's tap is still on the exchange, but it is not too late.
>
> You are root on a lab copy of the Counting House portal, the ludgate firewall in front of it, and the Camden Town branch app. Make the portal safe from Old Joe's machine without locking out the customers or the branch.
>
> `ssh root@<Ubuntu VM 1 in your range> -p 2226` (password: `<posted>`)
>
> When you're done, ask for the verdict from Kali: `nc <Ubuntu VM 1> 1845`

The opening quote is from Dickens (1843), so it's public domain.

Flag: `Flag{g0d_bl3ss_us_3v3ry_0n3}` (from the judge when all six checks pass)

Hints:

1. The firm's own rule from the CCCS roadmap: migration isn't done while the classical algorithms are still switched on.
2. Read `/var/log/gatehouse.log` while you run `/srv/camden-pc/counting-desktop`. You've seen this drop before.
3. Three files, three fixes: the portal's groups and protocols, the branch rule's TLS profile, and the app's fallback setting.

## Test checklist

- [ ] All five bundles download and match their hashes.
- [ ] `python3 -I solve/solve_stage1.py` prints the stage 1 flag.
- [ ] `python3 -I solve/solve_stage2.py` prints the stage 2 flag.
- [ ] In Wireshark 4.6, the hybrid ClientHello on the branch tap shows as reassembled from two segments, and the DC tap shows only the first.
- [ ] `python3 -I solve/solve_stage4.py` prints the stage 4 flag (needs fpylll).
- [ ] In each team range, `nc <host> 1843` shows Old Joe's banner.
- [ ] `python3 -I solve/solve_stage5.py <host> 1844` prints the stage 5 flag. The forgery search averages about 500,000 tries (about 25 s in pure Python).
- [ ] `python3 -I solve/solve_stage3.py <host> 1843` prints the stage 3 flag.
- [ ] Wireshark 4.6 decrypts the ledger stream with `solve/out/ledger_key.pem`.
- [ ] In each team range, `nc <vm1> 1845` reports 1 of 6 checks on a fresh box.
- [ ] `ssh root@<vm1> -p 2226`, run `solve/stage6_fix.sh` there, then `nc <vm1> 1845` shows 6 of 6 and the stage 6 flag.
- [ ] `docker compose -p redemption down -v && docker compose -p redemption up -d` puts the box back to 1 of 6.
