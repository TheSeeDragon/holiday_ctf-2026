SCROOGE & MARLEY
CORNHILL, LONDON

TO:    E. Scrooge
FROM:  B. Cratchit
DATE:  11 January 1988
RE:    Where the visitor calls from

Sir,

The visitor never dialled our lines direct. Every one of his sessions
came in over the TIDINGS network through our gateway, ludgate. These are
his sessions, from cornhill's and ludgate's login records (GMT):

  cornhill tty07  Thu 24 Dec 23:40 - 00:04
  cornhill tty07  Fri 25 Dec 23:51 - 00:05
  cornhill tty07  Mon 28 Dec 00:11 - 00:31
  cornhill tty07  Mon 28 Dec 23:39 - 23:41
  cornhill tty07  Wed 30 Dec 00:06 - 00:11
  ludgate  tty03  Wed 30 Dec 00:18 - 00:31

I asked everybody along the line for their records:

  ludgate_calls.log   TIDINGS: every call into ludgate.
  nordgate_calls.txt  NORDGATE, the international gateway in Copenhagen, for
                      the calls it passed to TIDINGS. They keep their
                      own local time.
  toll_records.txt    The telephone office that serves the two AURORA
                      network access points the calls came from. Local
                      time again. Their engineer apologises: nobody has
                      set the exchange clock against the time signal
                      since the autumn, and he thinks it gains.
  directory.txt       Who owns the numbers in the toll records.

Every one of those sessions was one telephone call. Find the telephone.

B.C.

FLAG FORMAT:  Flag{<town>-<calling number, digits only>}
              e.g. Flag{Anytown-12345678}
