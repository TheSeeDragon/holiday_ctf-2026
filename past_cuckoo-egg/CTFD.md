# Cuckoo's Egg: CTFd setup and test sheet

Organizers only. The flags are in this file.

## Challenges

| # | Name | Unlocks after | Players get | Flag |
| --- | --- | --- | --- | --- |
| 1 | The missing pence | — | `stage1_accounting.tar.gz` | `Flag{dilber_12.40}` |
| 2 | The printout | 1 | `stage2_printout.tar.gz` | `Flag{/usr/lib/atrun}` |
| 3 | The password file | 2 | `stage3_passwd.tar.gz` | `Flag{humbug}` |
| 4 | The cuckoo's nest | 3 | SSH login, `stage4_nest.tar.gz` as fallback | `Flag{oldjoe-/usr/lib/tmac/tmac.j-hT3vKm9x}` |
| 5 | The trace | 3 | `stage5_trace.tar.gz` | `Flag{Rovaniemi-96031842}` |

Use static, case-sensitive flags. Each bundle has a README.txt with the story and the flag format, so the CTFd text can stay short.

SHA-256 to paste into the challenge text:

```
6dceb4b276f4bdae8d32c007d375dd2e2d9f76a581da72917fdbbf1d31579ca1  stage1_accounting.tar.gz
9bca4692b3954754369401a75a228a93c85e75677ad164e822bf3cf3a054afcf  stage2_printout.tar.gz
24e8efefca29c8aa20344dfe2f8f71b1b58d575e77deb46b7c660d8e19c28716  stage3_passwd.tar.gz
cad7b33173bda166fa043a73555f0b1d631f12247651e2ede522edc036364c83  stage4_nest.tar.gz
34ab7ec3559e9933b07409c22845a5128f949d3733b50ffda43c45ead54c5d72  stage5_trace.tar.gz
```

## Challenge text for stage 4

**SCROOGE & MARLEY**, CORNHILL, LONDON

**TO:** B. Cratchit, Clerk
**FROM:** E. Scrooge
**DATE:** 2 January 1988
**RE:** What the visitor left behind

Cratchit,

You have found how our visitor got in. Now find what he left behind. A man who takes that much trouble to get into a house does not plan to knock next time.

You tell me you have pulled the disk out of ludgate, the TIDINGS network gateway, and mounted it on cornhill where he cannot touch it. Good. Search both machines. I want every way back in that he made for himself, and I want them found before he comes back to use one.

Do not tell me he took nothing. Every visitor takes something.

E.S.

---

## Step into the machine room

Log in to cornhill yourself:

    ssh past@<vm1> -p 2222
    password: <password>

The Ghost of Christmas Past boots the machine for you. After about ten seconds you reach cornhill's `login:` prompt. Log in as the clerk, `cratchit`, with the password you cracked in **The Password File**.

The gateway's disk is mounted read-only at `/mnt/ludgate`.

**About the machine room**

- This is a real 4.3BSD system on an emulated VAX-11/780. You get the tools of 1986, such as `csh`, `find`, `grep`, `awk`, `od` and `strings`. Many modern options do not exist yet.
- Each connection gets its own fresh machine. Anything you change disappears when you disconnect.
- If Backspace leaves characters on the screen, type `stty crt`.
- `logout` returns you to the `login:` prompt, as a real terminal would. To leave, press Enter, then `~`, then `.`.
- An idle session closes after 45 minutes.

---

## What to find

1. An account on ludgate that should not be there and has never been used.
2. A program on ludgate that hands out root, hidden where nobody looks.
3. A trap on cornhill that caught somebody's password, and the password it caught.

**Flag format:** `Flag{<account>-<full path of the program>-<password>}`

Example: `Flag{someone-/usr/bin/example-secret}`

---

## Can't reach the machine room?

If you can't use SSH, download **stage4_nest.tar.gz** instead. It holds both machines' files, exported from the same disks, with their owners, permissions and dates kept. The machine room is the intended way in. The tarball is the same evidence without the period tools.

SHA-256: `cad7b33173bda166fa043a73555f0b1d631f12247651e2ede522edc036364c83`

## Test checklist

1. Download each bundle from CTFd and check its SHA-256.
2. Run each solve script against the downloaded copy: `python3 solve/solve_stageN.py <unpacked dir>` (stage 4 takes the tarball path).
3. Submit each flag, and a wrong flag, in CTFd.
4. Check the unlocks: 2 after 1, 3 after 2, both 4 and 5 after 3.
5. From a player machine, `ssh past@<vm1> -p 2222`. Expect the login prompt in about 10 seconds. Log in as `cratchit` / `humbug`.
6. On VM 1, run `python3 container/test_session.py` for a scripted solve through the spawner.
7. Open several sessions at once and watch `docker stats`. Close them and check `docker ps --filter label=cuckoo.box` is empty.
8. Check that `ssh -L`, `ssh -D` and `scp` to port 2222 all fail.

## Hints (if you use them)

| Stage | Hint |
| --- | --- |
| 4 | Compare the gateway's accounts with its backup. Then compare its setuid files with cornhill's. |
| 4 | What does Cratchit's `.login` put first in his path? |
| 4 | `last` here only reads the local wtmp, but `grep` reads any file. |
| 5 | Copenhagen and Finland do not keep London time. |
| 5 | Read the telephone engineer's apology again. |
