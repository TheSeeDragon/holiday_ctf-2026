#!/bin/sh
# Build the cuckoo-box image.
# Usage: build_image.sh WORK VAX780
#   WORK    the build_disks.py work folder (boot, cornhill.disk, ludgate.disk)
#   VAX780  the patched simulator from gen/box/build_simh.sh
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
CTX=$(mktemp -d)
trap 'rm -rf "$CTX"' EXIT
cp "$2" "$CTX/vax780"
cp "$1/boot" "$1/cornhill.disk" "$1/ludgate.disk" "$CTX/"
cp "$HERE/Dockerfile" "$HERE/supervisor.py" "$CTX/"
docker build ${DOCKER_BUILD_ARGS:-} -t cuckoo-box:latest "$CTX"
