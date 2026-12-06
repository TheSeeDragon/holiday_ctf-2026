#!/usr/bin/env python3
"""Write a SIMH .tap tape image from files and record sizes.

Usage: mktap.py out.tap file:recsize [file:recsize ...]

Each file becomes one tape file of fixed-size records (the last record is
padded with zeros), followed by a tape mark. Two tape marks end the tape.
"""
import struct
import sys


def write_file(out, path, recsize):
    with open(path, "rb") as f:
        data = f.read()
    for off in range(0, len(data), recsize):
        rec = data[off:off + recsize]
        if len(rec) < recsize:
            rec += b"\0" * (recsize - len(rec))
        hdr = struct.pack("<I", len(rec))
        out.write(hdr + rec + hdr)
    out.write(struct.pack("<I", 0))  # tape mark


def main():
    with open(sys.argv[1], "wb") as out:
        for spec in sys.argv[2:]:
            path, size = spec.rsplit(":", 1)
            write_file(out, path, int(size))
        out.write(struct.pack("<I", 0))


if __name__ == "__main__":
    main()
