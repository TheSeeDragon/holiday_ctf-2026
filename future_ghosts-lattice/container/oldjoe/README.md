# Old Joe's quantum shop (stage 3 service)

One container per team range. Plain TCP on port 1843. No third-party packages.

## Build

1. In the repo root, run `nix-shell`, then `python3 gen/build.py`. This writes `container/oldjoe/build/secrets.json` (p and q of the ledger key). Keep it out of CTFd and out of player ranges except inside this image.
2. `docker build -t ghosts-oldjoe -f container/oldjoe/Dockerfile container/oldjoe`

Not yet built as an image: the build workspace had no access to Docker Hub. The service was tested by running `oldjoe_qpu.py` directly.

## Run in a team range

```
docker run -d --name oldjoe --restart unless-stopped \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  --memory 128m --cpus 0.5 --pids-limit 32 \
  -p 1843:1843 ghosts-oldjoe
```

- Egress: none needed. Allow inbound 1843 from the team's own range only (the Kali VM).
- The range is offline once the CTF starts: `docker save` the image and `docker load` it into the Ubuntu VM 1 template beforehand.
- State: none. Each connection is independent. Restarting loses nothing.
- Limits in the code: 64 runs per connection, 32 connections at once, 10 minute idle close, 4096-byte lines.
- Cost: about 30 MB RAM. One run takes a few milliseconds of CPU.
- Logs: one line per connection on stderr with the run count.

## Local test

```
OLDJOE_SECRETS=container/oldjoe/build/secrets.json OLDJOE_PORT=18430 python3 -I container/oldjoe/oldjoe_qpu.py &
python3 -I solve/solve_stage3.py 127.0.0.1 18430
```
