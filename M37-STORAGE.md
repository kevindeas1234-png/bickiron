# M37 — storage sectioned for an AI, not for a person

**Status:** specification. Written 2026-12-31, from the owner's two sentences: *"maybe we need a new way to
section storage devices as the AOS can then be used in a raid array"* and *"sectioned in a way that suits AI"*.
**Depends on:** `STORE_BASE` (the store must take base and size from outside), the block layer, M32 (health by
serial), M29 (journal).
**Decisions in force:** 35 (pool, mirror before stripe, RAID5 refused), 24, 29.

## Why a filesystem-shaped layout is the wrong shape

A human filesystem is organised for **a person browsing**: folders, names, paths. Its assumptions are that
files are opened by name, kept for a long time, and rarely re-read in their entirety.

An AI's storage use is different in four ways that change the layout:

1. **It never browses.** It asks for objects by *meaning* ("what did I learn about virtio?") and needs a
   provenance-tagged answer, not a directory listing.
2. **Its working set and its knowledge have opposite shapes.** Turns and lessons are tiny, frequent,
   append-only and precious. Models, datasets and artefacts are enormous, sequential, and read-mostly. Putting
   them in one address space forces one to pay for the other's fragmentation.
3. **It writes to correct itself, not to edit.** A lesson is superseded by a later lesson; it is never
   rewritten. In-place mutation of learned state is how a memory becomes unverifiable.
4. **It must be able to audit its own memory.** Every object carries a checksum, so a scan can say "these
   bytes are what was written" without trusting an index.

## The section that follows from those four facts

Not sized by taste: each extent exists because one kind of write has a different price.

| extent | write pattern | protection | rebuildable? |
|---|---|---|---|
| **LOG** — turns, records, lessons (hash-chained) | tiny, append-only, constant | **mirror** (2 members): the crown jewels | no — this is the truth |
| **INDEX** — meaning → object hash, embeddings | churn, large | none needed | **yes**, by replaying LOG |
| **BLOB** — models, datasets, images, build artefacts | huge, sequential, read-mostly | per-chunk checksums; single copy | from outside (re-download) |
| **SCRATCH** — compiles, temps, test disks | constant churn, wears cells | none | no — **first to be lost** |
| **CHECKPOINT** — full snapshots of agent state | periodic, ring | ring keeps the last N | derived from LOG + BLOB |

**Eviction order, declared rather than discovered:** SCRATCH first, then INDEX (it rebuilds), then CHECKPOINT
(oldest first). **LOG and BLOB are never evicted by policy** — a human decides, because those are the record
and the work.

## The API that makes it "for AI"

The agent never names a path. Four calls, and the layout disappears behind them:

    remember(kind, content, provenance)   -> object hash      append to LOG (and BLOB if large)
    recall(query)                         -> [records]        meaning search over INDEX, tagged with provenance
    verify(hash)                          -> ok / mismatch    recompute against the copy
    room(kind)                            -> bytes available  "how much more may I learn before I must ask?"

`room(kind)` is the one that matters most and is missing from every filesystem I know: **an agent must be able
to ask how much memory it has left before it starts remembering**, or it will discover exhaustion by failing.

## What this buys the RAID question

Membership becomes a property of *extents*, not of disks: the LOG extent is the one declared `mirror`, so a
pool of two devices protects exactly the thing that must not be lost and spends nothing mirroring scratch.
Concatenation across members is invisible above the extent map; a degraded pool is reported per extent, so
"my lesson log is degraded" and "my scratch space is gone" are different messages - which is right.

## Pass conditions

1. A pool of two devices, LOG mirrored: a record written survives the removal of **either** device, and the
   pool reports degraded with the extent named.
2. INDEX deleted entirely: `recall` returns nothing until the index is rebuilt from LOG, then returns the same
   answers as before.
3. `room(kind)` is accurate to within one allocation unit, and the agent refuses a write that would exceed its
   declared budget **before** writing it.
4. A corrupted BLOB chunk is detected by checksum, reported by hash, and never silently used.
5. Rebuild is never automatic: a re-added member does nothing until a human runs the rebuild, and the refusal
   is recorded.

## What this is not

* **Not a filesystem.** No names, no directories, no permissions, no tools that expect POSIX.
* **Not a database.** No queries beyond the four calls above; INDEX is a cache with a rebuild path.
* **Not RAID5/6.** Decision 35 stands: refused, with the reason written down.

## Order of work

1. Extent map + member superblock (`pool id`, member index, extent base/size, checksum) — a **one-member**
   pool is a drop-in replacement for today's fixed base, which is `STORE_BASE` finished.
2. LOG extent on one device, mirrored on two; degraded reporting.
3. INDEX as a rebuildable cache; `recall` over it.
4. `room(kind)` and per-extent budgets, enforced before the write.
5. BLOB chunking + checksums; then CHECKPOINT ring.
