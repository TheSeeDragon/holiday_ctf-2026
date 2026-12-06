# Cuckoo's Egg: stages 1 to 5

Generators, solves and the live box for the Christmas Past Cuckoo's Egg challenge. Stages 1, 2, 3 and 5 are CTFd downloads. Stage 4 is a 4.3BSD VAX that players reach over SSH, with a tarball as the fallback.

## Layout

```
past_cuckoo-egg/
  shell.nix     nix-shell with python3, passlib and pexpect
  gen/          generators and config.json
  gen/box/      SIMH tools that build the stage 4 disks
  container/    the stage 4 container, SSH spawner and deploy guide
  solve/        reference solve scripts
  challenges/   build output
```

## Build stages 1 to 5

Run from `past_cuckoo-egg/`:

```
nix-shell
python3 gen/build.py
```

The build writes these files to `challenges/`:

| File | Upload to CTFd? |
| --- | --- |
| `stage1_accounting.tar.gz` | Yes, on stage 1 |
| `stage2_printout.tar.gz` | Yes, on stage 2 |
| `stage3_passwd.tar.gz` | Yes, on stage 3 |
| `stage4/` | No. Inputs for the stage 4 disks |
| `stage5_trace.tar.gz` | Yes, on stage 5 |
| `SHA256SUMS` | Paste each hash into its challenge text |
| `flags.txt` | No. Organizers only |

The same `gen/config.json` always gives the same files. Every date, name and place comes from that file.

## Build the stage 4 box

Stage 4 needs three more steps. `container/README.md` covers them in full.

1. Build the patched simulator: `gen/box/build_simh.sh OUTDIR`.
2. Build the disks: `VAX780=OUTDIR/vax780 python3 gen/box/build_disks.py DIST WORK`. `DIST` holds the four 4.3BSD files from TUHS, unzipped: `stand`, `miniroot`, `rootdump` and `usr.tar`.
3. Build the image: `container/build_image.sh WORK OUTDIR/vax780`.

For the fallback download, run `python3 gen/box/export_tarball.py WORK challenges/stage4_nest.tar.gz`.

## Verify

```
python3 solve/solve_stage1.py
python3 solve/solve_stage2.py
python3 solve/solve_stage3.py
python3 solve/solve_stage4.py
python3 solve/solve_stage5.py
python3 container/test_session.py
```

Each solve must print the flag in `challenges/flags.txt`. `solve_stage4.py` reads the fallback tarball. `test_session.py` logs in through the real spawner and solves stage 4 on the live box.

## Stage 1: The missing pence

Setting: Scrooge & Marley, a Cornhill firm that sells machine time to City clients, December 1987. The machine's accounts and the client ledger disagree by 124 pence.

Players get a month of `lastcomm` output and the client ledger. The `dilber` account used 12.40 CPU seconds and has no billing address, so the ledger leaves it out.

Clues for later stages:

- `jmarley` belongs to the dead partner, yet it is active late on Christmas Eve on `tty07`.
- `dilber` is active while the office is shut and runs `.x` with the superuser flag `S`.
- On 28 December `dilber` runs `cat` and `chmod` as root. That is the su trojan going into Cratchit's `~/bin`.
- At 09:14 on 29 December Cratchit's `su` runs `stty`, `date` and `mv` before the real `su`. That is the trojan firing.

No two users share a terminal at once, so stage 4 can rebuild `wtmp` from these sessions.

Flag: `Flag{dilber_12.40}`

## Stage 2: The printout

Raw line monitor captures from the dial-in lines. On Christmas Eve the intruder uses `postboy`, a setuid root mail helper, to move a dropper over `/usr/lib/atrun`. Cron runs it as root at 23:50.

Flag: `Flag{/usr/lib/atrun}`

## Stage 3: The password file

`cornhill`'s `/etc/passwd` with DES crypt hashes and a wordlist. Five accounts crack. Root's password is fixed in `stage3.fixed` so that stage 4 can reveal it. It is not in the wordlist and takes about a GPU-day to brute force.

Flag: `Flag{humbug}`

## Stage 4: The cuckoo's nest

Players log in to `cornhill` as `cratchit` / `humbug`. The gateway `ludgate` is mounted read-only at `/mnt/ludgate`. They hunt three things:

| Part | Find | How |
| --- | --- | --- |
| a | `oldjoe`, a second uid 0 account on ludgate | `awk -F: '$3 == 0'`, or diff against `/etc/passwd.bak`. `grep oldjoe` finds nothing in ludgate's `wtmp` |
| b | `/usr/lib/tmac/tmac.j`, a setuid root shell | `find -perm -4000` on both hosts and compare |
| c | `~cratchit/bin/.su`, a csh password trojan, and its log `/usr/spool/uucppublic/.l` | Cratchit's path puts `~/bin` first. The log holds root's password |

Flag: `Flag{oldjoe-/usr/lib/tmac/tmac.j-hT3vKm9x}`

The intruder's timeline that stage 4 adds:

| When (GMT) | Host | Event |
| --- | --- | --- |
| 28 Dec 00:15 | cornhill | `dilber`, root through `.x`, writes `~cratchit/bin/su` |
| 29 Dec 09:14 | cornhill | Cratchit types `su`. The trojan logs root's password, prints `Sorry` and renames itself `.su` |
| 30 Dec 00:07 | cornhill | `dilber` reads the log |
| 30 Dec 00:18 | ludgate | A network call logs in as `cratchit` on `tty03`. He reuses the same password on both hosts |
| 30 Dec 00:19 | ludgate | `su` to root with the captured password. Root's hash is the same on both hosts |
| 30 Dec 00:21 | ludgate | Accounting off. `acct` ends at 00:20 |
| 30 Dec 00:23 | ludgate | `oldjoe` added. `tmac.j` planted a minute later |
| 2 Jan 17:42 | ludgate | Cratchit shuts the gateway down and pulls the disk |

### How the disks are made

`gen/stage4.py` writes each host's files and a timeline script. `gen/box/build_disks.py` installs stock 4.3BSD from the TUHS tapes once. Then for each host it:

1. clones the base disk and puts the files on a tape
2. boots once to patch the kernel (version string, GMT)
3. boots again and runs the timeline in the guest

The timeline sets the guest clock before each step, so the guest's own `cp`, `chmod` and `mv` give every file real 1987 mtimes and ctimes. `wtmp`, `lastlog` and `acct` are written in the 4.3BSD VAX formats (`gen/bsdrec.py`).

4.3BSD quirks that matter to players:

- `last` and `lastcomm` have no `-f` option. They can't read ludgate's logs in place, but `grep` and `strings` work.
- `lastlog` is indexed by uid, so `oldjoe` shares root's slot.
- `mount` has no `nosuid`, so `tmac.j` really gives root.

## Stage 5: The trace

Stages 4 and 5 both unlock when stage 3 is solved. Stage 5 needs nothing from stage 4.

Every intruder session came in over the TIDINGS network. Cratchit's memo lists the six sessions in GMT. Players get four records, each in its own time:

| File | Kept by | Clock |
| --- | --- | --- |
| `ludgate_calls.log` | TIDINGS, at the gateway `ludgate` | GMT |
| `nordgate_calls.txt` | NORDGATE, the international gateway in Copenhagen | GMT+1 |
| `toll_records.txt` | The Lapland telephone office, for calls to the two AURORA network access numbers | GMT+2, and the exchange clock runs 190 s fast |
| `directory.txt` | The same office | |

To solve it:

1. Find each session in ludgate's log. All six come from the international gateway, `9045 00pp`, where `pp` is the gateway port.
2. Match port, destination and time in NORDGATE's records, after subtracting an hour. All six come from PAD `RVN-2`.
3. In the toll records for RVN-2's number `960 21000`, after subtracting two hours, find the number that was on the line for the whole of every session.

Traps:

- The 24 December session falls on 25 December in Finland.
- Taken at face value, the right number's calls start after the sessions do. Lehto, M. covers 5 of 6 and looks like the answer.
- Corrected by about three minutes, only `960 31842` (Korvatunturi Radio Club, Rovaniemi) covers all six. The memo says the engineer thinks the clock gains.

The intruder's sessions come from stage 4 (cornhill's `wtmp` and the ludgate visit). The benign network sessions are the dial-in sessions stage 2 captured. The towns, area codes and numbers are fictional.

Flag: `Flag{Rovaniemi-96031842}`

## Notes

- All names, hosts and the firm are fictional and themed on A Christmas Carol.
- The `atrun` name still needs a check against the book. To change it, edit `planted_file` in `gen/config.json`.
