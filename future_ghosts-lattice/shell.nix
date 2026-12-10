# Tools for building and solving The Ghost's Lattice (Future track).
# Add packages to the lists below as later stages need them.
{ pkgs ? import <nixpkgs> {} }:
let
  py = pkgs.python3.withPackages (ps: with ps; [
    cryptography   # certificates, AES-GCM, ECDH points
    gmpy2          # safe-prime search for the ledger RSA key
    fpylll         # LLL for the stage 4 reference solve (needs cysignals outside nix)
  ]);
in pkgs.mkShell {
  packages = [ py pkgs.wireshark-cli ];
}
