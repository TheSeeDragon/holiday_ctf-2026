Christmas Day, 2035. Cornhill.

The ghost leads you past the counting house, down the cellar steps, to the
Strongroom: the firm's vault, with a door that only opens for firmware the
firm has signed. Old Joe has been at it all night with a lamp and a pencil.

"They sign with hashes now," he says. "No quantum machine breaks that, they
tell me. One-time keys, used once and thrown away. Only somebody forgot to
throw them away."

The vault's update port is in your team's range (see the challenge text).
It installs any Strongroom S2 firmware that carries a valid signature from
the firm's key, as long as it's new and not a downgrade.

Get a new firmware image accepted. See what the vault holds.

Files
  keys/strongroom-signing.pub   the firm's LMS public key (RFC 8554)
  firmware/                     every release the firm has signed, .fw and .sig
  tools/lms_verify.py           the vault's own signature check
  tools/strongroom_push.py      sends a firmware image and signature to the vault
  ops/                          what the facilities team left behind
