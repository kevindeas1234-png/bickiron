#!/usr/bin/env python3
"""build-aos.py - one command that produces the BICKIRON artefact, with a manifest.

    py tools\\build-aos.py            build dist/bickiron-<version>.tar.gz and SHA256SUMS
    py tools\\build-aos.py --list     say what would go in, and what is deliberately left out
    py tools\\build-aos.py --verify   re-hash an existing artefact against its manifest

WHY THIS EXISTS

The owner, 2026-12-31: *"We also need to be saving this as a rebuildable AOS, with all the capabilities as
a true AOS and a separate addon build for the console!"*

He was pointing at the difference between a repository that builds a kernel and a system that can be
reconstructed. Until now, the node's /etc/anvil files, its units and its state were assembled by hand over
three weeks - so a rebuild meant finding the person who did it.

WHAT IS IN IT, AND WHAT IS NOT

In:  the tracked tree at HEAD - kernel sources and the build scripts, the node's tools, the units, the
     configuration that the node's state is generated from, the documents, VERSION, the licence.
Out: build outputs, logs, images, history snapshots (all reproducible or evidence, neither belongs in a
     source artefact), and **console.py** - that is Pritchel, a separately licensed add-on (Decision 21).
     The exclusion is enforced here, not left to good intentions: if a file that looks like the console is
     tracked in this tree, the build fails and says so.

The manifest is SHA-256 for every file, plus VERSION and the store format id, because an artefact that
cannot be compared to another one is not reproducible, it is just a tarball.
"""

from __future__ import annotations

import hashlib
import io
import os
import subprocess
import sys
import tarfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")

# The boundary, as code. Decision 21: the kernel stays MIT and contains only what the hardware needs;
# everything that makes a desktop is Pritchel, in its own repository, under its own licence.
FORBIDDEN = {
    "console.py": "Pritchel - the human interface is a separately licensed add-on (Decision 21)",
    "pritchel.py": "Pritchel - separate build, separate repository",
}

SKIP_DIRS = {".git", "build", "images", "logs", "history", "dist", "__pycache__",
             "zig", "nasm", "node_modules", "Lm studio tokens"}


def run(cmd, cwd=ROOT):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def tracked_files():
    """Every file git tracks at HEAD - the definition of 'the tree'."""
    out = run(["git", "ls-files"]).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def version():
    try:
        with io.open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as handle:
            return handle.read().strip() or "0"
    except OSError:
        return "0"


def format_id():
    """The on-disk store format, read from the kernel source rather than remembered."""
    try:
        with io.open(os.path.join(ROOT, "kernel", "store.c"), encoding="utf-8") as handle:
            for line in handle:
                if "SB_MAGIC" in line and '"' in line:
                    return line.split('"')[1]
    except OSError:
        pass
    return "unknown"


def excluded(paths):
    return [(p, FORBIDDEN[os.path.basename(p)]) for p in paths
            if os.path.basename(p) in FORBIDDEN]


def main(argv) -> int:
    paths = tracked_files()
    if not paths:
        print("[build] git lists no tracked files - is this the tree?")
        return 2

    bad = excluded(paths)
    if bad:
        print("[build] REFUSING: the tree contains the add-on, which is a separate licence and a")
        print("        separate build (Decision 21):")
        for path, why in bad:
            print("          %-28s %s" % (path, why))
        return 1

    ver = version()
    name = "bickiron-%s.tar.gz" % ver

    if "--list" in argv:
        print("[build] %s would contain %d tracked files" % (name, len(paths)))
        print("[build] version %s, store format %s" % (ver, format_id()))
        print("[build] excluded by design: console.py (Pritchel, Decision 21), and the untracked")
        print("        build/, images/, logs/, history/ - reproducible or evidence, not source")
        return 0

    os.makedirs(DIST, exist_ok=True)
    target = os.path.join(DIST, name)

    if "--verify" in argv:
        if not os.path.exists(target):
            print("[build] no artefact at %s - build it first" % target)
            return 2
        with tarfile.open(target, "r:gz") as tar:
            manifest = tar.extractfile("MANIFEST.sha256").read().decode().splitlines()
        ok = bad = 0
        with tarfile.open(target, "r:gz") as tar:
            members = {m.name: m for m in tar.getmembers() if m.isfile()}
            for line in manifest:
                if not line.strip() or line.startswith("#"):
                    continue
                want, rel = line.split("  ", 1)
                member = members.get(rel)
                if member is None:
                    print("  MISSING   %s" % rel)
                    bad += 1
                    continue
                got = hashlib.sha256(tar.extractfile(member).read()).hexdigest()
                if got == want:
                    ok += 1
                else:
                    print("  MISMATCH  %s" % rel)
                    bad += 1
        print("[build] %d file(s) match, %d do not" % (ok, bad))
        return 0 if bad == 0 else 1

    manifest = ["# BICKIRON %s - every file below, by SHA-256" % ver,
                "# store format %s" % format_id(),
                "# the console is NOT here: Pritchel is a separate licence and build (Decision 21)", ""]
    for rel in sorted(paths):
        with open(os.path.join(ROOT, rel.replace("/", os.sep)), "rb") as handle:
            manifest.append("%s  %s" % (hashlib.sha256(handle.read()).hexdigest(), rel))

    with tarfile.open(target, "w:gz") as tar:
        for rel in sorted(paths):
            tar.add(os.path.join(ROOT, rel.replace("/", os.sep)), arcname=rel)
        data = ("\n".join(manifest) + "\n").encode()
        info = tarfile.TarInfo("MANIFEST.sha256")
        info.size = len(data)
        info.mtime = 0
        tar.addfile(info, io.BytesIO(data))

    with open(target + ".sha256", "w", encoding="utf-8") as handle:
        handle.write("%s  %s\n" % (hashlib.sha256(open(target, "rb").read()).hexdigest(), name))

    print("[build] %s" % os.path.relpath(target, ROOT))
    print("[build] %d tracked files, version %s, store format %s" % (len(paths), ver, format_id()))
    print("[build] manifest: MANIFEST.sha256 inside the artefact; %s.sha256 beside it" % name)
    print("[build] verified with: py tools\\build-aos.py --verify")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
