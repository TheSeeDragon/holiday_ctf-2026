#!/bin/sh
# Build the patched SIMH vax780 used by stage 4 and 6.
#
# Ubuntu's simh 3.8.1 package cannot boot 4.3BSD: vax780_defs.h checks
# (val + 0x800000) on a signed int, and modern gcc folds the overflow away,
# so the kernel's first MTPR to P1BR faults. -fwrapv fixes that. The patch
# adds idle detection for the 4.3BSD idle loop, which SIMH 3.8.1 lacks.
#
# Usage: build_simh.sh OUTDIR   (needs deb-src enabled and build-essential)
set -e
OUT=$(cd "${1:-.}" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$(mktemp -d)
cd "$WORK"
apt-get source -qq simh
cd simh-3.8.1
sed -i 's/\r$//' VAX/vax_cpu1.c   # the source ships with CRLF line ends
patch -p0 < "$HERE/simh-3.8.1-43bsd-idle.patch"
make vax780 CC="gcc -fcommon -std=c99 -O2 -fwrapv -fno-strict-aliasing -U__STRICT_ANSI__ -D_GNU_SOURCE -I ." \
    NETWORK_OPT= LIBS="-lm -lrt"
cp vax780 "$OUT/vax780"
echo "built $OUT/vax780"
