SCROOGE & MARLEY
RECOVERED PASSWORD FILE

Cratchit saved the password file off cornhill after the break-in. The
visitor got onto the machine by guessing weak passwords, and Mr Scrooge
wants to know whose. Several of the clerks chose badly.

  passwd        the /etc/passwd from cornhill, traditional DES crypt
  wordlist.txt  words worth trying first

Recover the password for the clerk's own account, cratchit.

On Kali, John reads the file as it stands:

  john --format=descrypt --wordlist=wordlist.txt passwd
  john --show --format=descrypt passwd

hashcat wants only the hash field:

  cut -d: -f2 passwd | grep -v '^[*]*$' > hashes.txt
  hashcat -m 1500 -a 0 hashes.txt wordlist.txt

Note: traditional DES crypt uses only the first 8 characters of a
password, so a longer password is no stronger than its first 8.

FLAG FORMAT:  Flag{<cratchit's password>}
