#!/bin/sh
# Lay out the Redemption box files. Used by the Dockerfile, and by the local
# test with DEST=/some/root. Run from container/redemption/.
set -e
D=${DEST:-}
install -d "$D/etc/counting/tls" "$D/etc/gatehouse" "$D/srv/camden-pc" "$D/usr/local/sbin" \
           "$D/usr/local/lib/redemption" "$D/var/log" "$D/run/svc" "$D/root"
install -m 0755 box/countingd box/gatehoused box/svc box/redemption-init "$D/usr/local/sbin/"
install -m 0644 box/tlsprobe.py "$D/usr/local/lib/redemption/"
install -m 0644 box/etc/server.conf "$D/etc/counting/server.conf"
install -m 0644 build/counting.crt "$D/etc/counting/tls/counting.crt"
install -m 0600 build/counting.key "$D/etc/counting/tls/counting.key"
install -m 0644 box/etc/gatehouse.conf "$D/etc/gatehouse/gatehouse.conf"
install -m 0644 box/etc/CountingHouseDesktop.ini "$D/srv/camden-pc/CountingHouseDesktop.ini"
install -m 0755 box/counting-desktop "$D/srv/camden-pc/counting-desktop"
install -m 0644 box/etc/README.txt "$D/root/README.txt"
touch "$D/var/log/gatehouse.log"
