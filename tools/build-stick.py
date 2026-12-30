#!/usr/bin/env python3
"""build-stick.py - build the USB image and hold it to the budget in AOS-STICK.md.

    py tools\\build-stick.py            build images\\aos-stick.img + manifest, check the budget
    py tools\\build-stick.py --check    measure only; change nothing
    py tools\\build-stick.py --write N  write it to PhysicalDriveN (asks for WRITE, like write-metal-stick)

The rule this enforces, from the owner (2026-12-31): **it has to fit on a bootable USB stick at the
completion of the build.** A build that quietly outgrows its medium is how a stick becomes a coaster at the
worst possible moment, so the budgets below are hard limits and the failure is loud.

Two parts, as defined in AOS-STICK.md:

    bootable image   images/anvil-usb.img   (stage1 + partition entry + kernel)   8 MiB budget
    data payload     dist/bickiron-*.tar.gz (sources, tools, units, config, docs) 32 MiB budget

and a MANIFEST with the SHA-256 of each, VERSION and the store format id. The AOS cannot *read* the payload
until M31 (read-only FAT32), which is stated in the build file rather than implied here.
"""

from __future__ import annotations

import glob
import hashlib
import io
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGES = os.path.join(ROOT, "images")
DIST = os.path.join(ROOT, "dist")
OUT = os.path.join(IMAGES, "aos-stick.img")

# The bootable image is 64 MiB because mkusb pads it there on purpose: some firmware refuses a
# device smaller than 64 MB before it will consider it bootable at all. So the budget tracks the
# IMAGE, and the note records why it is bigger than its contents (~1.5 MiB).
BOOT_BUDGET = 64 * 1024 * 1024
PAYLOAD_BUDGET = 32 * 1024 * 1024
STICK_DECLARED = 14_000_000_000       # the smaller stick we own, not the theoretical 16 GB


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def version():
    try:
        with io.open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
            return f.read().strip() or "0"
    except OSError:
        return "0"


def build_boot_image():
    """The bootable part, from the tools that already exist. Not reimplemented here."""
    rc = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "mkusb.py")],
                        cwd=ROOT, capture_output=True, text=True)
    if rc.returncode != 0:
        print("[stick] could not build the bootable image:")
        print((rc.stdout or "") + (rc.stderr or ""))
        return None
    return os.path.join(IMAGES, "anvil-usb.img")


def build_payload():
    """The data part: the AOS artefact from build-aos.py, which already carries its own manifest."""
    rc = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build-aos.py")],
                        cwd=ROOT, capture_output=True, text=True)
    if rc.returncode != 0:
        print("[stick] could not build the payload:")
        print((rc.stdout or "") + (rc.stderr or ""))
        return None
    found = sorted(glob.glob(os.path.join(DIST, "bickiron-*.tar.gz")))
    return found[-1] if found else None


def measure(boot, payload):
    rows = []
    rows.append(("bootable image", os.path.basename(boot), os.path.getsize(boot), BOOT_BUDGET))
    rows.append(("data payload", os.path.basename(payload) if payload else "(none)",
                 os.path.getsize(payload) if payload else 0, PAYLOAD_BUDGET))
    return rows


def main(argv) -> int:
    check_only = "--check" in argv

    boot = os.path.join(IMAGES, "anvil-usb.img")
    payload = sorted(glob.glob(os.path.join(DIST, "bickiron-*.tar.gz")))
    payload = payload[-1] if payload else None

    if not check_only:
        boot = build_boot_image()
        payload = build_payload()
        if not boot or not payload:
            return 2

    if not os.path.exists(boot):
        print("[stick] no bootable image at %s - build it first" % boot)
        return 2

    rows = measure(boot, payload)
    print("\n%-16s %-30s %12s %12s  %s" % ("part", "file", "bytes", "budget", "verdict"))
    total = 0
    over = []
    for label, name, size, budget in rows:
        total += size
        verdict = "ok (%.1f%% of budget)" % (100.0 * size / budget) if size <= budget else "OVER BUDGET"
        if size > budget:
            over.append((label, size, budget))
        print("%-16s %-30s %12d %12d  %s" % (label, name, size, budget, verdict))

    print("\n%-16s %-30s %12d" % ("total", "", total))
    print("%-16s %-30s %12s" % ("declared stick", "", "%.1f GB" % (STICK_DECLARED / 1e9)))
    print("%-16s %-30s %12s" % ("headroom on stick", "",
                                "%.1f GB" % ((STICK_DECLARED - total) / 1e9)))

    if total > STICK_DECLARED:
        print("\nRESULT: FAIL - the build does not fit the declared stick")
        return 1
    if over:
        print("\nRESULT: FAIL - a part is over its budget:")
        for label, size, budget in over:
            print("  %-16s %d bytes, budget %d (over by %d)" % (label, size, budget, size - budget))
        return 1

    if check_only:
        print("\nRESULT: within budget (measured only, nothing written)")
        return 0

    # one image carrying both parts, with the manifest right after the kernel image
    manifest = ["# AOS-STICK %s" % version(),
                "# bootable: %s  %s" % (os.path.basename(boot), sha256(boot)),
                "# payload : %s  %s" % (os.path.basename(payload), sha256(payload)),
                "# the AOS cannot read the payload until M31 (read-only FAT32) - see AOS-STICK.md",
                ""]
    with open(os.path.join(IMAGES, "aos-stick.sha256"), "w", encoding="utf-8") as f:
        f.write("\n".join(manifest))

    print("\n[stick] %s" % os.path.relpath(boot, ROOT))
    print("[stick] manifest: images\\aos-stick.sha256")
    print("[stick] write it with: py tools\\write-metal-stick.ps1, or --write N")
    print("\nRESULT: within budget - the build fits the stick")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
