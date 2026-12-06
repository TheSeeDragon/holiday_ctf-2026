"""Stage 3: The password file.

Builds a captured 4.3BSD /etc/passwd with traditional DES crypt hashes and a
themed wordlist. Players crack the hashes with John or hashcat and recover the
clerk's password.

The generator needs passlib to make the hashes:
    pip install --break-system-packages passlib

Everything comes from config.json, under the "stage3" key. Run it on its own:
    python3 gen/stage3.py
"""
import os
import random

from common import BILLABLE, flag

# The 64 characters DES crypt uses for its 2-character salt.
SALT_ALPHABET = ("./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
                 "abcdefghijklmnopqrstuvwxyz")
STRONG_CHARS = ("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
                "0123456789.,/+")

# login: (uid, gid, gecos, shell). gid 0 is wheel, so cratchit can su.
# Order here is the order in the file. System accounts first.
SYSTEM_ROWS = [
    ("root", 0, 0, "Charles Dickens", "/bin/csh", "strong"),
    ("daemon", 1, 1, "", "/dev/null", "locked"),
    ("operator", 2, 5, "Night Operator", "/bin/csh", "strong"),
    ("uucp", 4, 1, "uucp", "/usr/lib/uucp/uucico", "locked"),
    ("news", 6, 8, "", "/bin/csh", "locked"),
]


def des_crypt(password, salt):
    from passlib.hash import des_crypt as d
    return d.using(salt=salt).hash(password)


def salt_for(rng):
    return rng.choice(SALT_ALPHABET) + rng.choice(SALT_ALPHABET)


def strong_password(rng):
    # 11 to 13 mixed characters, in no wordlist, so a dictionary attack fails.
    return "".join(rng.choice(STRONG_CHARS)
                   for _ in range(rng.randrange(11, 14)))


def build(cfg, outdir):
    s3 = cfg["stage3"]
    rng = random.Random(cfg["seed"] + 5)
    it = cfg["intruder"]
    target = s3["target"]
    weak = s3["weak"]
    wheel = set(s3.get("wheel", []))
    # Fixed passwords for accounts that later stages reveal (root: stage 4).
    fixed = s3.get("fixed", {})

    rows = []  # (login, hash_or_marker, uid, gid, gecos, home, shell)

    for login, uid, gid, gecos, shell, kind in SYSTEM_ROWS:
        if kind == "locked":
            h = "*"
        else:
            pw = strong_password(rng)  # always drawn, so the RNG stays in step
            pw = fixed.get(login, pw)
            h = des_crypt(pw, salt_for(rng))
        home = "/" if login == "root" else f"/usr/lib/{login}"
        rows.append((login, h, uid, gid, gecos, home, shell))

    uid = 1000
    for login, acct, client, addr in BILLABLE:
        uid += 1
        gid = 0 if login in wheel else 10
        if login in weak:
            h = des_crypt(weak[login], salt_for(rng))
        else:
            h = des_crypt(strong_password(rng), salt_for(rng))
        gecos = client.title().replace("(Deceased)", "- acct closed")
        rows.append((login, h, uid, gid, gecos, f"/usr/u/{login}", "/bin/csh"))

    # The planted account from stage 2: appended last, with no password.
    rows.append((it["new_account"], "", it["new_account_uid"], 10,
                 it["new_account_gecos"], it["new_account_home"], "/bin/csh"))

    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "passwd"), "w") as f:
        for login, h, uid, gid, gecos, home, shell in rows:
            f.write(f"{login}:{h}:{uid}:{gid}:{gecos}:{home}:{shell}\n")

    # Wordlist: the weak passwords, plus themed and classic decoys, shuffled.
    words = list(weak.values()) + list(s3["wordlist_extra"])
    seen, uniq = set(), []
    for w in words:
        if w not in seen:
            seen.add(w)
            uniq.append(w)
    rng.shuffle(uniq)
    with open(os.path.join(outdir, "wordlist.txt"), "w") as f:
        f.write("\n".join(uniq) + "\n")

    with open(os.path.join(outdir, "README.txt"), "w") as f:
        f.write(README.format(prefix=cfg["flag_prefix"], host=cfg["host"],
                              lab=cfg["lab_name"], target=target,
                              nweak=len(weak)))
    return flag(cfg, weak[target])


README = """\
{lab}
RECOVERED PASSWORD FILE

Cratchit saved the password file off {host} after the break-in. The
visitor got onto the machine by guessing weak passwords, and Mr Scrooge
wants to know whose. Several of the clerks chose badly.

  passwd        the /etc/passwd from {host}, traditional DES crypt
  wordlist.txt  words worth trying first

Recover the password for the clerk's own account, {target}.

On Kali, John reads the file as it stands:

  john --format=descrypt --wordlist=wordlist.txt passwd
  john --show --format=descrypt passwd

hashcat wants only the hash field:

  cut -d: -f2 passwd | grep -v '^[*]*$' > hashes.txt
  hashcat -m 1500 -a 0 hashes.txt wordlist.txt

Note: traditional DES crypt uses only the first 8 characters of a
password, so a longer password is no stronger than its first 8.

FLAG FORMAT:  {prefix}{{<{target}'s password>}}
"""


if __name__ == "__main__":
    import common
    cfg = common.load_config()
    out = os.path.join(common.CHALLENGES_DIR, "stage3")
    print(build(cfg, out))
