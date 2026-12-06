# Stage 4 box: deploy on Ubuntu VM 1

Each SSH connection gets its own throwaway container. The container boots a SIMH VAX-11/780 running 4.3BSD as `cornhill`, with `ludgate`'s disk attached read-only. The player sees only a serial line to the guest, never the SIMH console and never a shell in the container.

## What is in the image

| File | What it is |
| --- | --- |
| `vax780` | SIMH 3.8.1, patched (see `gen/box/build_simh.sh`) |
| `boot` | The 4.3BSD standalone boot program, taken from the `stand` tape file |
| `cornhill.disk` | RA81 image. Each session copies it into its own tmpfs |
| `ludgate.disk` | RA81 image. All sessions share it read-only |
| `supervisor.py` | Entrypoint. Boots the VAX, answers the boot prompts, relays the player |

## Measured cost

| Item | Value |
| --- | --- |
| SSH connect to `login:` prompt | 8 to 9 seconds |
| RAM per session | About 61 MB (cap 256 MB) |
| Idle CPU per session | 3% to 27% of a core with 6 sessions on 2 cores. Expect less on VM 1 |
| Image | 660 MB on disk |

## Build

Option A, from source. Needs `deb-src` enabled and `build-essential`.

1. Run `gen/box/build_simh.sh /opt/cuckoo` to build `/opt/cuckoo/vax780`.
2. Put the TUHS files `stand`, `miniroot`, `rootdump` and `usr.tar`, unzipped, in `/opt/cuckoo/dist`.
3. Run `python3 gen/build.py` to write `challenges/stage4/`.
4. Run `VAX780=/opt/cuckoo/vax780 python3 gen/box/build_disks.py /opt/cuckoo/dist /opt/cuckoo/work`. This takes about 2 minutes. `pexpect` must be installed.
5. Run `container/build_image.sh /opt/cuckoo/work /opt/cuckoo/vax780`.

Option B, prebuilt. `cuckoo-box-prebuilt.tar.gz` holds `vax780`, `boot` and both disks, built and tested.

1. Run `tar --sparse -xzf cuckoo-box-prebuilt.tar.gz -C /opt/cuckoo`.
2. Run `container/build_image.sh /opt/cuckoo/cuckoo-box-prebuilt /opt/cuckoo/cuckoo-box-prebuilt/vax780`.

## Player login

Players run `ssh past@<vm1> -p 2222` with the password posted in CTFd.

1. Create the user: `useradd -m -s /bin/sh past`, then `passwd past`.
2. Do not add `past` to the `docker` group. That group is root on the host.
3. Install the spawner: `install -o root -g root -m 755 container/cuckoo-run /usr/local/sbin/cuckoo-run`.
4. Install the sudo rule: `install -o root -g root -m 440 container/sudoers.cuckoo /etc/sudoers.d/cuckoo`, then check it with `visudo -cf /etc/sudoers.d/cuckoo`.
5. Install the sshd config: `install -m 644 container/sshd_cuckoo_config /etc/ssh/sshd_cuckoo_config`.
6. Test the config: `/usr/sbin/sshd -t -f /etc/ssh/sshd_cuckoo_config`.
7. Start it: `/usr/sbin/sshd -f /etc/ssh/sshd_cuckoo_config`. For a service, copy `ssh.service` to `ssh-cuckoo.service` and point it at this config.
8. Open port 2222 in the firewall.

## Limits and isolation

`cuckoo-run` starts each container with these limits:

- `--network none`. The guest has no network at all.
- `--read-only` root, plus a 256 MB `noexec` tmpfs for the session's disk copy.
- `--memory 256m`, `--cpus 0.5` and `--pids-limit 32`.
- `--cap-drop ALL`, `no-new-privileges`, and a non-root user (uid 10001).
- At most 40 boxes at once. Set `CUCKOO_MAX` in `cuckoo-run` to change that.
- A hard stop at 50 minutes. The supervisor also disconnects after 45 idle minutes.

Escape paths we closed:

- The SIMH console (`^E` gives `sim>`, and `!` runs commands) stays on a pty that only the supervisor reads. A test confirms `^E` from the player reaches the guest.
- The relay passes raw bytes and has no escape character, unlike a `telnet` client.
- Guest root is expected, through `.x` or `tmac.j`. It only controls the emulated VAX.

For defence in depth, turn on Docker's `userns-remap` in `/etc/docker/daemon.json`.

## Reset and clean-up

Nothing persists. The container runs with `--rm`, and the session's disk copy lives in its tmpfs. To clear stuck boxes: `docker ps -q --filter label=cuckoo.box | xargs -r docker kill`.

## Test

```
python3 container/test_session.py
```

This logs in through `cuckoo-run` as a player would, solves stage 4, and prints the flag.
