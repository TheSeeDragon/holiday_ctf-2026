# Stage 4 (and later stage 6) box: SIMH VAX-11/780 running 4.3BSD.
# One container per SSH session. Built by build_image.sh, which puts the
# patched vax780, the 4.3BSD standalone boot and the two disks in context.
FROM ubuntu:24.04
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -u 10001 -M -d /nonexistent -s /usr/sbin/nologin box
COPY --chmod=0555 vax780 supervisor.py /box/
COPY --chmod=0444 boot cornhill.disk ludgate.disk /box/
USER 10001:10001
ENTRYPOINT ["python3", "/box/supervisor.py"]
