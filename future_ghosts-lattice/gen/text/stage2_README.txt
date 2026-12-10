The ghost does not take you forward this time. It points back, to the same
Christmas Eve, and to a small office in Camden Town.

The firm's inventory calls the Counting House portal quantum-safe. The
server offers X25519MLKEM768, and most customers get it. But Old Joe's tap
shows the Camden Town branch talking to the portal with plain x25519, and
every one of those sessions is in his sack.

Tim Cratchit noticed the branch was slow. He never asked why it was also
unsafe. Two things had to go wrong for that to happen: something on the way
broke the hybrid handshake, and something on the branch PC hid the break.

You have two taps of the same evening, one on the branch LAN and one in the
datacentre core behind the ludgate firewall, plus what Tim gathered for his
ticket.

Name the firewall rule that broke the hybrid handshake and the client
setting that hid it.

Flag format: Flag{<rule ID>-<setting name>}
Example:     Flag{EDGE-01-use_proxy}
