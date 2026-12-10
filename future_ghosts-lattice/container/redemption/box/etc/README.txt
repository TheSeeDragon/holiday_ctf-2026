CHRISTMAS MORNING, 2026.

You wake in your own bed. The curtains are still on their rings. It's
Friday 25 December 2026, and nothing the ghosts showed you has happened yet.

Old Joe's tap is still on the Ludgate exchange. Everything that leaves
this firm today is still going into his sack. But it is not too late.

You are root on a lab copy of the Counting House portal and everything in
front of it. Make the portal safe from Old Joe's machine without locking
out a single customer or the Camden Town branch.

  /etc/counting/server.conf       the portal (svc restart counting)
  /etc/gatehouse/gatehouse.conf   ludgate, the edge firewall (svc restart gatehouse)
  /var/log/gatehouse.log          what ludgate did
  /srv/camden-pc/                 the Camden Town branch app and its config
                                  run ./counting-desktop to see what the branch sees

  svc start|stop|restart|status|logs counting|gatehouse|sshd

Traffic into ludgate comes in on two uplinks:
  port 7000  the Ludgate exchange (customers, source 203.0.113.10)
  port 7040  the Camden Town branch (source 192.0.2.40)
The portal itself listens on 443 behind it.

When you think the firm is safe, ask for the verdict from your Kali VM:
  nc <this VM> 1845

The verdict checks, from outside this box:
  - a customer offering only X25519MLKEM768 gets in
  - nobody gets in with classical key exchange alone, or with TLS 1.2
  - the branch gets a hybrid handshake through ludgate
  - the branch app no longer falls back to classical groups, and connects
    with X25519MLKEM768 as configured

Break anything you like. To start again, ask an organiser to reset your box.
