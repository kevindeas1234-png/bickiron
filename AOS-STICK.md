# AOS-STICK — the build file for the stick, kept current as we go

**Status:** living. Started 2026-12-31. **Every change to what goes on the stick updates this file first**,
then the builder, then the image. If the two disagree, the build fails.

Owner: *"I want you to save this in a separate build file to be updated as we go, it has to fit on a bootable
usb stick at the completion of the build!"*

## What this file is

The single definition of the thing that gets written to a USB stick: what is on it, how big each part is
allowed to be, and how we know it is ready. It is deliberately separate from `M36-REBUILD.md` (which is about
rebuilding a *node*) because the stick has a different job and a hard limit: **it must fit, and it must boot.**

## Contents, and the budget

| part | what | budget | today |
|---|---|---|---|
| **boot sector + kernel** | `images/anvil-usb.img` — stage1 with a real partition entry, kernel in partition 1 | **64 MiB** (the firmware floor: `mkusb` pads deliberately, contents are ~1.5 MiB) | 64 MiB |
| **data payload** | `dist/bickiron-<version>.tar.gz` — sources, tools, units, config, docs, manifest | **32 MiB** | 0.4 MiB |
| **manifest** | SHA-256 of both parts, `VERSION`, store format id | 4 KiB | — |
| **reserve** | room for the record to grow and for firmware padding | rest | — |

**Hard rule:** `tools/build-stick.py` **fails** if either part exceeds its budget, or if the combined image
exceeds the stick size declared below. A build that silently outgrows its medium is how a stick becomes a
coaster at the worst moment.

**Stick declared:** 16 GB (a 14.53 GB SanDisk is the one on the desk; the budget is set against the smaller
of the sticks we own, so it never surprises us).

## Acceptance — when this build is "ready"

1. `py tools/build-stick.py` writes the image and a manifest, and **passes the budget check**.
2. The image **boots**: the serial log shows `BICKIRON KERNEL ONLINE`, the store self-test completes, and
   the suite's markers appear (the same log the harness grades).
3. The payload's manifest verifies against the file on the stick.
4. Writing it to the stick does not need a filesystem on it yet — **which is the open item**: the AOS cannot
   *read* the payload until M31 (read-only FAT32). Until then the payload travels as a blob and is checked
   host-side, and this file says so plainly rather than implying the machine can read its own stick.

## Update log — newest first

* **2026-12-31** — file created. Parts: bootable image (8 MiB budget), payload (32 MiB budget), manifest.
  Builder `tools/build-stick.py` written; budget check implemented; **M31 (FAT32) recorded as the blocker**
  for the AOS reading its own payload.
* *(next entry goes here, and the budget table above is edited the same day the contents change)*

## What is deliberately not on the stick

* **The console.** Pritchel is a separate build under its own licence (Decisions 21/33); the stick carries the
  AOS, and the owner's PC carries the interface.
* **Logs, images from past runs, history snapshots.** Evidence and reproducible output, not contents.
* **Any secret** — no SSH keys, no tokens, no passwords. A stick is the most losable object in this project.
