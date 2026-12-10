# Redemption box (stage 6). Debian 13 ships OpenSSL 3.5, which speaks X25519MLKEM768.
# After `python3 gen/build.py` (writes build/):
#   docker build -t ghosts-redemption -f container/redemption/Dockerfile container/redemption
#   docker build -t ghosts-redemption-judge -f container/redemption/Dockerfile.judge container/redemption
FROM debian:trixie-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends openssl openssh-server python3 procps nano vim-tiny less \
      iproute2 netcat-openbsd tcpdump ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && openssl version | grep -q '^OpenSSL 3\.[5-9]'
COPY . /tmp/redemption
RUN cd /tmp/redemption && sh install.sh && rm -rf /tmp/redemption \
 && rm -f /etc/ssh/ssh_host_* \
 && sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin yes/' /etc/ssh/sshd_config \
 && echo 'cat /root/README.txt' >> /root/.profile
# The root password is set at run time from ROOT_PASSWORD (see docker-compose.yml).
RUN printf '#!/bin/sh\necho "root:${ROOT_PASSWORD:-humbug}" | chpasswd\nexec /usr/local/sbin/redemption-init\n' > /usr/local/sbin/entry \
 && chmod 0755 /usr/local/sbin/entry
EXPOSE 22 7000 7040
CMD ["/usr/local/sbin/entry"]
