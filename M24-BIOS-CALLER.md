# M24 — the kernel borrows the firmware's disk driver

**Status:** in progress. The mode switch works; the sector transfer does not.

**Boot from a partitioned hard disk: done (2026-12-23).** See "The boot half" below.
The store cannot yet share that disk — it would format over its own boot sector — and
that is the next piece of work.
**Depends on:** M14 (boot), M20 (records).
**Sandbox:** unchanged. File-backed images, `-snapshot` for tests, no NIC.

## The principle, first

**BICKIRON writes sectors, not files.** There is no FAT, no exFAT, no NTFS driver, and none is planned
near-term. A Windows-formatted stick is, to this kernel, a sequence of blocks with a structure it
cannot read. So:

- the log goes into a **reserved LBA range** of the medium BICKIRON booted from — not into a file
- the witness reads those same raw sectors back through `\\.\PhysicalDriveN`, the way `write-stick.ps1`
  already does
- **a second stick is for Linux, not for BICKIRON.** Linux has filesystems; this doesn't
- if files are ever needed, that is its own milestone, and the first version is a **read-only FAT**
  driver, because FAT is the only format a boot medium is guaranteed to use

Anyone expecting "save the log to the USB" to produce a text file has the wrong model, and the wrong
model is what turns a working feature into a bug report.

## What works (verified)

- Switch to real mode and back: breadcrumbs `1..a` on QEMU's debug port, no crash
- The BIOS teletype service returns with the character printed
- All sixteen IRQ vectors gated; a spurious IRQ7 is recorded rather than fatal
- The boot drive number reaches the kernel: `drive=0x80`, `known=1`
- `AH=00h` (reset) **returns** with carry set — so the call convention, the DAP, the segments and the
  stack are all sound

## The boot half — verified 2026-12-23

BICKIRON booted from a **partitioned hard disk** for the first time, from an image built
by `tools/mkbootdisk.py` (stage1 at LBA 0 with the partition entry written into its own
bytes, kernel at LBA 2048, type 0x83, 64 MiB).

The boot sector has always known how to do this — it reads the table it was booted with
and takes partition 1's first LBA as the kernel's address — but **no image had ever
exercised that path**, so the code was unproven and the only thing that had ever booted
was a floppy. Now both have.

Same build, same disk image, only the boot device changed:

| | floppy | partitioned disk |
|---|---|---|
| boot path marker | `C` (CHS fallback) | **`L`** (extended LBA reads) |
| boot drive reported to the kernel | `0x00` | `0x80` |
| serial log length | 131 lines | 131 lines |
| differing lines | — | **4**, all explained below |
| store hashes | `rec0 0x23f9753d`, `superblock 0x661fc21c`, `region 0x50370dfe` | **identical** |
| QEMU exit | 33 | 33 |

The four differences: the boot-path marker, the boot drive number, and the two lines of
the `log.flush` attempt — which still fails (`ok=0`, `why=0`) on both devices, because
`AH=43h` is exactly the thing this milestone is stuck on. Its hash differs between the
two runs only because the drive number is part of what it tried to write.

### The collision this exposed, and the next piece of work

`kernel/block.c` **prefers AHCI**, deliberately: on metal it is the only driver that can
exist. But that means the moment BICKIRON boots from a disk on the AHCI controller, the
store targets **the disk it booted from** — and `store_init` formats LBA 0 as its
superblock, which is the boot sector. The machine would erase the thing that starts it
on first boot, and never boot again.

The test above avoided it by booting from an IDE disk (AHCI absent, so the store fell
back to virtio). That is a way to prove the boot path, not a design.

The fix is a **base LBA for the store**: `STORE_BASE`, with the superblock at
`STORE_BASE`, data from `STORE_BASE + 16`, and capacity taken from the medium rather
than from a constant. One disk then holds all of it — boot sector, kernel, store — with
the store's first sector at, say, 256, well clear of the kernel's 96.

**Pass condition for that piece:** boot from the disk, format the store, power off,
boot again from the same disk, and the second boot finds the records the first one
wrote — with the boot sector still intact and the hash of LBA 0 unchanged.

## What does not

**`AH=43h` (extended write) never returns.** Reset goes through the same trampoline and comes back;
the write hangs inside the transfer, waiting on something that never arrives — IRQ14 not reaching the
BIOS's real-mode handler is the leading candidate.

Consequence: `M24_ENABLED` is `0`. A kernel that hangs on its way out is worse than one that says it
cannot save.

## The two experiments that come next

| # | Experiment | What it distinguishes |
|---|---|---|
| 1 | `AH=08h` — get drive parameters | returns instantly, transfers nothing. If it succeeds, the drive number and DAP are right and only completion is broken |
| 2 | drop the `sti` before `AH=43h` | if the BIOS is waiting on an interrupt our real-mode IVT cannot serve, polling may finish the transfer |

`log: why=0xNN01` now prints the BIOS `AH` code, so whichever run returns carries the reason with it.

## What this deliberately is not

- **Not a driver.** No AHCI, no NVMe, no USB stack — the firmware already has all three
- **Not fast.** One sector per call, real-mode switch each time. Fine for a log; useless for a store
- **Not a filesystem.** See the principle above

## What this proves, and does not

**Proves:** the kernel can leave a record on its own medium without a single device driver, which is the
difference between a machine that reports and a machine that can only be watched.

**Does not prove:** anything about performance, or about writing to a medium the firmware does not
already boot from. Second disks, partitions and files all remain out of scope.

## STORE_BASE — the design, settled 2026-12-31

Attempting A1 (route A) is what forced this to the front: a program placed at LBA 4096 came back as
**the store's data** (`fnv 0x4d7705c5` instead of `0xb3a9be1d`), because the store formats and writes over
every sector of its device (SYMPTOMS row 99). A program needs a place the store will not eat, and a disk
that ANVIL boots from needs an LBA 0 the store will not overwrite. Both are the same missing idea: **the
store must know where it begins and where it ends.**

### The layout, in full

    [0 .. base)                        NOT the store's. Boot sector, partition table, kernel, anything.
    base + 0                           superblock
    base + 1                           policy (survives a format, as it does today)
    base + 2 .. base + 15              reserved, zeroed by the format
    base + 16 .. data                  records, REC_SECTORS (4) each
    .. device_end - PROGRAM_RESERVE    last record
    device_end - 64 .. device_end      PROGRAM RESERVE: images a program can occupy (A1)

### The superblock, format `AOSRS002`

| offset | field | why it is there |
|---|---|---|
| 0x00 | magic `AOSRS002` | a format and a version, **not a brand** (row 85) |
| 0x08 | version = 2 | |
| 0x0C | rec_sectors | |
| 0x10 | data_start = 16 | |
| 0x14 | **base** | new: where this store begins. A reader can no longer assume zero |
| 0x18 | count | committed records |
| 0x1C | **capacity** | new: how many slots this medium gives **at this base** |
| 0x20 | fnv over 0x00..0x1F | |

The base and the capacity go **in the record**, not in a constant, for the same reason the format id does:
a reader must be able to say what the layout is from the media alone. `evt id=store.super` gains `base=`
and `capacity=` so a log states it too.

### The two rules that follow

1. **Nothing is assumed about the medium's start or end.** `capacity = (blk_capacity_sectors() - PROGRAM_RESERVE - base - DATA_START) / REC_SECTORS`, computed at first use and written to the superblock. An 8 MiB disk at base 0 gives what it gives today, minus the reserve.
2. **A format touches only `[base, device_end - PROGRAM_RESERVE)`.** LBA 0 is untouched when base > 0, which is the whole point of the milestone. Proven by hashing LBA 0 before and after.

### Bases in use

* **test disk: base 0** — nothing of the machine's lives there, and the existing hashes stay comparable.
* **boot disk: base 8192** — the partition starts at 2048 and the kernel occupies 2048..2208 with room to grow; 8192 leaves four megabytes of headroom for the kernel area before the store begins.

### The order, so the next session is mechanical

1. `store.c`: superblock v2 (base, capacity), `STORE_BASE` compile-time default, capacity from the device, format bounded by the reserve. Emit `base=` and `capacity=`.
2. `tools/rawstore_check.py`: model v2 — the host rebuilds the image *at a base*, so its hashes match the kernel's.
3. `verify.py`: a new epoch `AOSRS002` (the `EPOCHS` machinery exists for exactly this), with expectations computed at that base; `AOSRS001` stays for the logs already written.
4. `mkdisk.py`: place the plugin at `device_end - 64`, and print the reserve's fnv.
5. `kernel.c`: un-park `AOS_PLUGIN`, reading the image from the reserve instead of LBA 4096.
6. **The pass:** boot the disk image, format, write 64 records, power off, boot again, read them back with matching hashes; **LBA 0's hash unchanged**; the plugin in the reserve still matches its host hash after a format.

Steps 1–3 are one commit (the format), 4–5 the next (the reserve in use), 6 the proof. Nothing here is
guesswork; the only open question is a value - `PROGRAM_RESERVE = 64` sectors (32 KB) is generous for one
image and trivial to raise.

