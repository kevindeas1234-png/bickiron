# M36 — the rebuildable AOS, and the add-on as its own build

**Status:** specification, first piece built (`tools/build-aos.py`). Written 2026-12-31.
**Depends on:** everything that exists; **gates** publishing anything as a system rather than a repository.
**Decisions in force:** 21 (the human interface is a separately licensed add-on), 23 (no second interface),
29 (one version, and a format version separate from it), 32 (route A).

## The question this answers

The owner, 2026-12-31: *"We also need to be saving this as a rebuildable AOS, with all the capabilities as a
true AOS and a separate addon build for the console!"*

He is pointing at the gap between **a repository that builds a kernel** and **a system that can be rebuilt**.
Today: the kernel builds from `D:\OS`; the node's tools are deployed from `tools/`; but the node's
`/etc/anvil/*`, its systemd units and its state were assembled **by hand over three weeks**, and the console
(`console.py`) lives in a folder that is not a repository at all. Rebuild the PC tomorrow and the node does not
come back; rebuild the node and the console has to be found by hand.

**A true AOS is one where the machine can be reconstructed from the record, by someone who was not here.**

## The two artefacts

| artefact | contains | licence | builds with |
|---|---|---|---|
| **BICKIRON (the AOS)** | kernel sources and images, the node's tools, the configuration that the node's state is generated from, the units, the docs, `VERSION` | MIT | `tools/build-aos.py` |
| **Pritchel (the add-on)** | the console: panels, layout, input, the look of the thing | its own (Decision 21) | `tools/build-pritchel.py`, from its own repository |

The boundary is not a folder convention, it is a **contract**: the kernel serves five calls (M34/A3:
`panel_cell`, `panel_clear`, `panel_cursor`, `key_next`, `record_poll`) and Pritchel is a program that uses
them. Neither artefact links the other's code. An AOS build that contained console code, or a console build
that needed the kernel's source, would mean the licence question had quietly stopped being answerable.

## What "rebuildable" has to mean, concretely

1. **One command from a clean checkout** produces the artefact, and the artefact carries a **manifest of
   SHA-256** for every file plus `VERSION` and the format id (`AOSRS002` when STORE_BASE lands).
2. **No state lives only on a machine.** Anything the node needs is in the tree: `/etc/anvil/capabilities.json`
   and `paths.env` already are; the units in `tools/*.service`/`.timer` already are; the **ssh notice**,
   the **banner**, the **fstab/mount by PARTUUID** and the model service definition must be too.
3. **Rebuilding does not require the person to remember anything.** A `REBUILD.md` in the artefact, generated
   from the tree, that a stranger can follow: install Debian, unpack, run one script, verify one manifest.
4. **The build refuses to be quiet.** A file in the tree that the build does not know how to place is a
   failure, not a shrug - the same rule as `installed-check` and `deploy-node`.
5. **Two artefacts, two licences, no shared code.** Checked mechanically: the AOS bundle must not contain
   `console.py`, and the Pritchel bundle must not contain kernel sources. A grep, in the build, that fails.

## Pass conditions

1. From a clean clone, `py tools/build-aos.py` writes `dist/bickiron-<version>.tar.gz` plus `SHA256SUMS`, and
   a second run on the same commit produces **byte-identical** contents (reproducible enough to compare).
2. Unpacking the artefact on a bare Debian install and running its `rebuild.sh` produces a node that answers:
   tools installed, units enabled, capabilities and paths in place, console reachable.
3. `py tools/build-pritchel.py` produces the add-on from **its own repository**, and neither bundle contains
   the other's source - asserted by the build, not by intention.
4. `installed-check` and `source-check` pass against the rebuilt node: the machine matches the artefact.
5. A stranger, given only the artefact and `REBUILD.md`, gets a working node without asking a question.

## Order of work

1. **`tools/build-aos.py`** - git archive of `HEAD` + manifest + `VERSION` + licence, and a refusal list
   (the console). *Built today.*
2. **Move the remaining machine state into the tree**: `/etc/anvil/location`, the ssh banner (done), the
   mount definitions, the model service. Then the build can *generate* `/etc/anvil` instead of describing it.
3. **`rebuild.sh` generated into the artefact** - the sequence a stranger runs.
4. **`tools/build-pritchel.py`**, once Pritchel has a repository (it does not yet - `PRITCHEL.md` records it).
5. Prove pass conditions 1 and 2 on a spare disk, not on the node.

## What this is not

* **Not a distro.** No package manager, no base-system install. "Rebuild" means: Debian beneath, BICKIRON on
  top, one script, one manifest.
* **Not a release process yet.** Nothing is tagged or published by this; it makes the *artefact* exist so that
  publishing later has something true to publish.
* **Not a licence decision.** It *enforces* Decision 21 mechanically; the licence text for Pritchel stays the
  owner's call.
