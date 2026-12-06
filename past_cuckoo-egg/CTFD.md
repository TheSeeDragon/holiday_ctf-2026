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

## Suggested challenge text for stage 4

> Log in to Scrooge & Marley's machine as the clerk, with the password you cracked:
> `ssh past@<vm1> -p 2222` (password: `<set this>`), then at `login:` use `cratchit`.
> The gateway's disk is mounted read-only at `/mnt/ludgate`. Each connection gets its own fresh machine, which is lost when you disconnect. Sessions end after 45 idle minutes.
> If the SSH box is down, download `stage4_nest.tar.gz` instead.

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
