# Redemption (stage 6): box and judge

Two containers on Ubuntu VM 1 in each team range, from `docker-compose.yml`:

| Container | Image | Port on VM 1 | What it is |
| --- | --- | --- | --- |
| box | `ghosts-redemption` | 2226 (SSH) | Players are root here. Counting portal (OpenSSL 3.5 `s_server`), ludgate emulator (`gatehoused`), branch app copy |
| judge | `ghosts-redemption-judge` | 1845 | Tests the box from outside and prints the flag. Players never get a shell here |

The flag is only in the judge image. The judge reads the branch app config from a volume shared with the box. It refuses symlinks and non-regular files there and never echoes file contents, because players are root on the box and control that file.

## Build (on a build host with internet, before the CTF)

1. In the repo root: `nix-shell`, then `python3 gen/build.py`. This writes `container/redemption/build/` (portal certificate and key, judge flag). Keep `flag.txt` out of CTFd.
2. `docker build -t ghosts-redemption -f container/redemption/Dockerfile container/redemption`
3. `docker build -t ghosts-redemption-judge -f container/redemption/Dockerfile.judge container/redemption`
4. `docker save ghosts-redemption ghosts-redemption-judge | gzip > ghosts-redemption.tar.gz`, and `docker load` it into the Ubuntu VM 1 template with `docker-compose.yml`.

The box image is `debian:trixie-slim`, because Debian 13 ships OpenSSL 3.5. The Dockerfile fails the build if `openssl version` is older than 3.5.

Not yet built as images: the build workspace had no Docker Hub access. The scripts, the portal, the firewall emulator, the branch app and the judge were tested together on the host with OpenSSL 3.5.4 built from source.

## Run and reset

```
REDEMPTION_ROOT_PASSWORD='<posted in CTFd>' docker compose -p redemption up -d
docker compose -p redemption down -v && docker compose -p redemption up -d   # reset a team's box
```

`down -v` also resets the shared branch-app volume. Limits: box 512 MB, 1 CPU, 256 PIDs. Judge 128 MB, 0.5 CPU, read-only, no capabilities.

## Players

- `ssh root@<vm1> -p 2226` from Kali. `/root/README.txt` is shown at login.
- `nc <vm1> 1845` from Kali for the verdict. One run at a time, about 20 seconds when the branch path is broken (6-second timeouts), a few seconds when fixed.

## Local test without Docker (needs OpenSSL 3.5)

```
cd container/redemption && sh install.sh          # lays the box out under / (DEST= to change)
export OPENSSL=/path/to/openssl-3.5 LD_LIBRARY_PATH=/path/to/its/lib
svc start counting; svc start gatehouse
JUDGE_TARGET=127.0.0.1 JUDGE_FLAG=build/flag.txt JUDGE_PORT=18450 python3 -I judge/judge.py &
nc 127.0.0.1 18450                                # 1 of 6 at the start
sh ../../solve/stage6_fix.sh && nc 127.0.0.1 18450   # 6 of 6 and the flag
```
