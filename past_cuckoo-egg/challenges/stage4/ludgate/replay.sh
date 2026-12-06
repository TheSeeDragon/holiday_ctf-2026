#!/bin/sh
# replay for ludgate: generated, do not edit
PATH=/etc:/bin:/usr/ucb:/usr/bin; export PATH
date 8711161030.00 >/dev/null
sed -e 's/^hostname .*/hostname ludgate/' /etc/rc.local > /tmp/rc
cp /tmp/rc /etc/rc.local; rm -f /tmp/rc
cp /usr/tmp/s/files/usr/lib/crontab /usr/lib/crontab
/etc/chown 0 /usr/lib/crontab
chgrp 0 /usr/lib/crontab
chmod 644 /usr/lib/crontab
cp /usr/tmp/s/files/etc/ttys /etc/ttys
/etc/chown 0 /etc/ttys
chgrp 0 /etc/ttys
chmod 644 /etc/ttys
date 8711161120.00 >/dev/null
cp /usr/tmp/s/files/etc/group /etc/group
/etc/chown 0 /etc/group
chgrp 0 /etc/group
chmod 644 /etc/group
cp /usr/tmp/s/files/etc/motd /etc/motd
/etc/chown 0 /etc/motd
chgrp 0 /etc/motd
chmod 666 /etc/motd
mkdir /usr/u
/etc/chown 0 /usr/u
chgrp 0 /usr/u
chmod 755 /usr/u
mkdir /usr/u/scrooge
/etc/chown 1001 /usr/u/scrooge
chgrp 10 /usr/u/scrooge
chmod 755 /usr/u/scrooge
cp /usr/tmp/s/files/usr/u/scrooge/.cshrc /usr/u/scrooge/.cshrc
/etc/chown 1001 /usr/u/scrooge/.cshrc
chgrp 10 /usr/u/scrooge/.cshrc
chmod 644 /usr/u/scrooge/.cshrc
cp /usr/tmp/s/files/usr/u/scrooge/.login /usr/u/scrooge/.login
/etc/chown 1001 /usr/u/scrooge/.login
chgrp 10 /usr/u/scrooge/.login
chmod 644 /usr/u/scrooge/.login
mkdir /usr/u/cratchit
/etc/chown 1003 /usr/u/cratchit
chgrp 0 /usr/u/cratchit
chmod 755 /usr/u/cratchit
cp /usr/tmp/s/files/usr/u/cratchit/.cshrc /usr/u/cratchit/.cshrc
/etc/chown 1003 /usr/u/cratchit/.cshrc
chgrp 0 /usr/u/cratchit/.cshrc
chmod 644 /usr/u/cratchit/.cshrc
cp /usr/tmp/s/files/usr/u/cratchit/.login /usr/u/cratchit/.login
/etc/chown 1003 /usr/u/cratchit/.login
chgrp 0 /usr/u/cratchit/.login
chmod 644 /usr/u/cratchit/.login
mkdir /usr/lib/tidings
/etc/chown 40 /usr/lib/tidings
chgrp 40 /usr/lib/tidings
chmod 755 /usr/lib/tidings
cp /usr/tmp/s/files/usr/lib/tidings/lines /usr/lib/tidings/lines
/etc/chown 40 /usr/lib/tidings/lines
chgrp 40 /usr/lib/tidings/lines
chmod 644 /usr/lib/tidings/lines
cp /usr/tmp/s/files/usr/lib/tidings/padstat /usr/lib/tidings/padstat
/etc/chown 40 /usr/lib/tidings/padstat
chgrp 40 /usr/lib/tidings/padstat
chmod 755 /usr/lib/tidings/padstat
date 8712031120.00 >/dev/null
cp /usr/tmp/s/files/etc/passwd.bak /etc/passwd.bak
/etc/chown 0 /etc/passwd.bak
chgrp 0 /etc/passwd.bak
chmod 644 /etc/passwd.bak
date 8712300020.25 >/dev/null
cp /usr/tmp/s/files/usr/adm/acct /usr/adm/acct
/etc/chown 0 /usr/adm/acct
chgrp 0 /usr/adm/acct
chmod 644 /usr/adm/acct
date 8712300023.03 >/dev/null
cp /usr/tmp/s/files/etc/passwd /etc/passwd
/etc/chown 0 /etc/passwd
chgrp 0 /etc/passwd
chmod 644 /etc/passwd
rm -f /etc/passwd.dir /etc/passwd.pag
mkpasswd /etc/passwd
date 8712300023.55 >/dev/null
cp /bin/sh /usr/lib/tmac/tmac.j
chmod 4755 /usr/lib/tmac/tmac.j
date 8801021742.00 >/dev/null
cp /usr/tmp/s/files/usr/adm/messages /usr/adm/messages
/etc/chown 0 /usr/adm/messages
chgrp 0 /usr/adm/messages
chmod 644 /usr/adm/messages
date 8801021742.30 >/dev/null
cp /usr/tmp/s/files/usr/adm/wtmp /usr/adm/wtmp
/etc/chown 0 /usr/adm/wtmp
chgrp 0 /usr/adm/wtmp
chmod 644 /usr/adm/wtmp
cp /usr/tmp/s/files/usr/adm/lastlog /usr/adm/lastlog
/etc/chown 0 /usr/adm/lastlog
chgrp 0 /usr/adm/lastlog
chmod 644 /usr/adm/lastlog
date 8801021743.00 >/dev/null
rm -rf /usr/tmp/s
sync; sync
echo REPLAY-DONE
