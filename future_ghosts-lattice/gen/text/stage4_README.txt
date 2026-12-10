Christmas Eve, 2035. Old Joe's back parlour.

After Lot 1843-12 sold, Scrooge & Marley moved fast. A firm in Cheapside sold
them a new lock in three weeks, "the same maths as the standard, sized for
the tills". The year-end ledger archive went under it on 23 December.

Old Joe has the archive anyway. Lot 2035-12 came off a backup tape that
nobody wiped. He has no use for his quantum machine here. He says the new
lock is so small you can pick it with a pen and paper, if you know where to
push.

Files
  MARLEY-KEM.txt                      the contractor's design note
  marley_kem.py                       their reference implementation
  open_archive.py                     S&M's tool for opening the archive
  keys/sm-archive-2035.pub.json       the archive public key
  archive/ledger-2035.wrap.json       the archive key, wrapped with Marley-KEM
  archive/ledger-2035.enc             the archive, AES-256-GCM

open_archive.py needs the secret key as JSON: {"s": [[16 numbers], [16 numbers]]}
with each coefficient mod 3329. It needs the Python "cryptography" package.
