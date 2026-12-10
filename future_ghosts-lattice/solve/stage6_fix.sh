#!/bin/sh
# Reference fix for stage 6. Run as root on the Redemption box
# (ssh root@<vm1> -p 2226), then ask for the verdict from Kali: nc <vm1> 1845
set -e
# 1. Portal: hybrid key exchange only, TLS 1.3 only.
sed -i 's/^min_protocol *=.*/min_protocol = TLSv1.3/; s/^groups *=.*/groups       = X25519MLKEM768:SecP256r1MLKEM768/' /etc/counting/server.conf
# 2. ludgate: inspect the branch's ClientHello after reassembly, not from the first segment.
sed -i 's/^  tls-inspect strict-dlp$/  tls-inspect reassemble/' /etc/gatehouse/gatehouse.conf
# 3. Branch app: no silent fallback to classical groups, and report downgrades.
sed -i 's/^legacy_groups_on_timeout *=.*/legacy_groups_on_timeout = false/; s/^report_downgrade *=.*/report_downgrade = true/' /srv/camden-pc/CountingHouseDesktop.ini
svc restart counting
svc restart gatehouse
/srv/camden-pc/counting-desktop
