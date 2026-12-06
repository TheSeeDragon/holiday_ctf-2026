# Dev shell for the Cuckoo's Egg challenge generators and solve scripts.
# Run `nix-shell` in this directory to get python3 with the packages below.
#
# This shell is for building and testing the challenges. Players crack the
# stage 3 hashes on Kali with john and hashcat, which are not needed here.

{ pkgs ? import <nixpkgs> { } }:

let
  python = pkgs.python3.withPackages (ps: with ps; [
    passlib
    pexpect       # drives SIMH for the stage 4 disks and tests
    # Add future Python packages here, one per line, e.g.:
    # pycryptodome   # stage 5/6 crypto, if needed
    # pycryptodomex
  ]);
in
pkgs.mkShell {
  packages = [
    python
    # Add future command-line tools here.
    # SIMH comes from gen/box/build_simh.sh, not nixpkgs: stage 4 needs a
    # patched 3.8.1 (see that script for why).
  ];

  shellHook = ''
    echo "past_cuckoo-egg dev shell"
    echo "  $(python3 --version)"
    python3 -c 'import passlib, pexpect; print("  passlib", passlib.__version__, " pexpect", pexpect.__version__)'
  '';
}
