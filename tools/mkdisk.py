#!/usr/bin/env python3
"""Create the deterministic disk image BICKIRON reads from.

Sector 0 is a known pattern, so the kernel's hash can be checked against the
host's description of the same bytes. Everything after it is zero.

    py tools\\mkdisk.py images\\testdisk.img [--size-mib 8]
"""

from __future__ import annotations

import argparse
import hashlib
import os

SECTOR = 512
# The test medium is deliberately NOT branded: it used to contain the project's name, so
# renaming the project changed every hash derived from the disk - the values this project
# quotes as proof that a read was correct. Forty of them moved at once. A test pattern is
# a constant, not a slogan.
MAGIC = b"AOS VIRTIO TEST SECTOR 0"
LBA_MARKER = 2048                 # the "read an arbitrary sector" target


def build_sector(magic: bytes = MAGIC) -> bytes:
    """512 deterministic bytes: a header, a counter, then a filler pattern.

    `magic` is a parameter so a *historical* medium can be rebuilt exactly: the pattern
    was branded before 2026-12-24, and a checker that wants to grade a log from then has
    to be able to say what the medium held at the time. See verify.py's EPOCHS.
    """
    head = magic.ljust(64, b"\x00")
    counter = bytes(i & 0xFF for i in range(64))
    filler = hashlib.blake2b(head + counter).digest()
    block = head + counter + filler * ((SECTOR - 128 + len(filler) - 1) // len(filler))
    return block[:SECTOR]


def build_marker(head_text: bytes = b"AOS LBA 2048 MARKER") -> bytes:
    """Sector 2048: a header plus a pattern, so a wrong LBA cannot pass."""
    head = head_text.ljust(64, b"\x00")
    pattern = bytes((i * 13 + 7) & 0xFF for i in range(SECTOR - 64))
    return head + pattern


def fnv1a32(data: bytes) -> int:
    h = 2166136261
    for byte in data:
        h = ((h ^ byte) * 16777619) & 0xFFFFFFFF
    return h


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="build the virtio test disk")
    parser.add_argument("path")
    parser.add_argument("--size-mib", type=int, default=8)
    # M34 route A1: a program that is not the kernel, placed at a reserved LBA. The kernel
    # fetches it through the block layer and hashes it, so the host can check that the bytes
    # which arrived are the bytes which were written.
    parser.add_argument("--plugin", help="flat binary to place at --plugin-lba")
    parser.add_argument("--plugin-lba", type=int, default=4096)
    args = parser.parse_args(argv)

    size = args.size_mib * 1024 * 1024
    sector = build_sector()
    os.makedirs(os.path.dirname(os.path.abspath(args.path)), exist_ok=True)

    marker = build_marker()
    with open(args.path, "wb") as handle:
        handle.write(sector)
        handle.write(bytes(size - SECTOR))
        handle.seek(LBA_MARKER * SECTOR)
        handle.write(marker)
        if args.plugin:
            with open(args.plugin, "rb") as fh:
                image = fh.read()
            if len(image) > SECTOR:
                raise SystemExit("plugin is %d bytes; A1a reserves one sector (512)" % len(image))
            handle.seek(args.plugin_lba * SECTOR)
            handle.write(image.ljust(SECTOR, b"\x00"))

    print(f"[mkdisk] {args.path}  {size // (1024 * 1024)} MiB")
    print(f"[mkdisk] sector0 fnv1a32 = 0x{fnv1a32(sector):08x}")
    if args.plugin:
        with open(args.plugin, "rb") as fh:
            placed = fh.read().ljust(SECTOR, b"\x00")[:SECTOR]
        print(f"[mkdisk] plugin at lba {args.plugin_lba} fnv1a32 = 0x{fnv1a32(placed):08x}")
    print(f"[mkdisk] lba {LBA_MARKER} fnv1a32 = 0x{fnv1a32(marker):08x}")
    print(f"[mkdisk] sector0 sha256  = {hashlib.sha256(sector).hexdigest()[:32]}")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
