# Strongroom S2 update port (stage 5 service)

One container on Ubuntu VM 1 in each team range. Plain TCP on port 1844. No third-party packages.

## Build

1. In the repo root, run `nix-shell`, then `python3 gen/build.py`. This writes `container/strongroom/build/strongroom.json` (public key, hashes of the signed releases, latest version, flag) and copies `lms_verify.py` next to it. Keep the JSON out of CTFd: it holds the flag.
2. `docker build -t ghosts-strongroom -f container/strongroom/Dockerfile container/strongroom`
3. `docker save ghosts-strongroom | gzip > ghosts-strongroom.tar.gz`, then `docker load` it into the Ubuntu VM 1 template before the CTF. The range is offline once the CTF starts.

## Run

```
docker run -d --name strongroom --restart unless-stopped \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --memory 128m --cpus 0.5 --pids-limit 32 \
  -p 1844:1844 ghosts-strongroom
```

- Players reach it from their Kali VM in the same range.
- One JSON line in, one answer out: `{"firmware": base64, "signature": base64}`. Lines over 64 KB and requests slower than 60 s are refused.
- Stateless. A forgery that worked keeps working, and a team can't break it for itself.
- About 30 MB RAM. Verifying a signature takes about 1,100 hashes.

## Local test

```
STRONGROOM_CONFIG=container/strongroom/build/strongroom.json STRONGROOM_PORT=18440 python3 -I container/strongroom/strongroom_update.py &
python3 -I solve/solve_stage5.py 127.0.0.1 18440
```
