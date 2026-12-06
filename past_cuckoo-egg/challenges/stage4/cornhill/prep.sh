#!/bin/sh
# prep for cornhill: generated
PATH=/etc:/bin:/usr/ucb:/usr/bin; export PATH
rm -rf /usr/guest/*
cc -o /usr/tmp/kpatch /usr/tmp/s/files/usr/tmp/kpatch.c
/usr/tmp/kpatch /vmunix /usr/tmp/s/files/usr/tmp/kold /usr/tmp/s/files/usr/tmp/knew
echo '_tz?W 0' | adb -w /vmunix >/dev/null
echo '_tz+4?W 0' | adb -w /vmunix >/dev/null
rm -f /usr/tmp/kpatch
sync; sync
echo PREP-DONE
