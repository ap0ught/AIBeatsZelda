# `test_owmap_conformance.py`

The overworld decode, per cartridge, as a gate that can fail.

    python3 testing/test_owmap_conformance.py

`zelda/owmap.py:check()` is the only end-to-end validator of the geometry decode. It
walks `knowledge/rooms.json` - every overworld screen the bot has actually stood on -
re-decodes each one from the cartridge on disk, and diffs the two grids cell by cell.
It is the function that catches exactly the class of problem the next phase is about,
and **it is not a gate**: run as a module it prints one line and exits 0 either way.

    $ python3 -m zelda.owmap
    98 walked overworld screens, 98 decode exactly

    $ ZELDA_ROM=.../Zelda1_Redux_prg1.nes python3 -m zelda.owmap
    98 walked overworld screens, 53 decode exactly      <- 45 screens wrong, exit 0

Nothing asserts on that line. This file is the assertion. Four parts, in order:

  A. the layers `check()` aggregates, pinned on concrete screens - `squares()`,
     `_square_tiles()`, `cells()`, `info()`. These are the smallest units, so a
     failure names the layer instead of "98 screens wrong".
  B. `check()` on STOCK, asserted: every walked screen decodes, and the knowledge
     base has not lost one.
  C. `check()` on REDUX, in a subprocess, asserted against the CURRENT 53/98.
  D. the guard that keeps C honest when the Redux ROM is absent, and the work list
     that C prints.

## THE FRAMING OF PART C, and why it is not a dressed-up pass

Redux decodes 53 of 98. `assert exact == 98` for Redux would be a permanently red
test, and a permanently red test gets skipped - which is the failure mode this project
keeps hitting. So C does NOT assert 98. It asserts the number that was measured:

    n == 98, exact == 53, and the failing set is exactly the 45 room ids below, with
    the same per-room cell counts.

That is a **pinned known-issue list**, the same device `testing/test_ips_patch.py`
already uses for its MISMATCH/DEFECT checks: each of those asserts the *wrong* current
behaviour on purpose, prints `DEFECT`, and **fails the moment the code is corrected** -
which is the intended signal there and the opposite of the usual "test broke" meaning.
So a Redux geometry fix does not silently improve anything: it fails this file, prints
which rooms changed, and the constants here get edited deliberately. A regression fails
it too. Both directions are caught; neither is dressed up.

## THE REDUX GEOMETRY ROW LANDED 2026-10-05, AND IT DID NOT MOVE A NUMBER HERE

That device has now fired once, which is how it is supposed to be used. The row
(`zelda/profile.py`'s `GEOMETRY`, HANDOVER section 5 blocker 2) is a **deliberate no-op on
the decode**: all seven `Geometry` offsets are already correct for Redux, verified against
upstream's own `%org` directives, so `matched` flipped to True and `exact` stayed at 53.
Every constant below is unchanged and re-verified just now. `testing/test_geometry_redux.py`
asserts the no-op over all 128 screens and all 90,112 cells rather than trusting that
sentence.

Which is the whole lesson of `journal/50`, and the reason this list is pinned rather than
chased: **the decoder was never what was wrong.** 45 screens were wrong because
`knowledge/rooms.json` was recorded by walking *stock's* overworld while Redux genuinely
changed 52 of the 128 layout descriptors and square `$0C`. Fixing the decoder until it
agreed with a knowledge base recorded off a different overworld would have produced a
harness that is confidently wrong. The milestone is not 98/98; it is walking Redux's
overworld once to write `knowledge/rooms_redux.json`, and re-running `check()` against that.

**A green run of this file does NOT mean Redux works.** It means: stock is perfect, and
Redux is exactly as broken as it was on 2026-10-02 in a way that has not changed since.
The printed banner says so on every run, and the docstring you are reading says so.

## WHAT IT DOES NOT CLAIM

1. **It proves the decode matches the screens the bot WALKED on stock.** That is a
   98-screen sample of the overworld, not all 256 screen ids, and it is a sample
   collected by one route through one cartridge. It says nothing about the screens no
   bot ever stood on, and nothing about the 35 dungeon screens in the same file, which
   `check()` skips on the `key.startswith("L")` arm.

2. **The 53 is a measurement, not a specification.** Nobody has decided Redux's
   geometry should decode 53/98. It decodes that because the engine has one geometry
   row and Redux is not in it. The number records a starting position; it is not a
   target and it is not a bound on how far the fix goes.

3. **Nothing here runs an emulator.** So nothing here says a Redux ROM *boots*, plays,
   or behaves. It says its bytes decode differently. A decode that matched 98/98 would
   still not prove the hack runs.

4. **The Redux half is skipped when the ROM is absent, and that skip is the sharpest
   edge in this file.** See D, and the paragraph under "the missing cartridge" there
   for the reasoning and for `ZELDA_REQUIRE_REDUX=1`.

5. **The Redux ROM is a read-only input.** It lives outside this repository, in another
   project's build output. This file opens it for reading, hashes it, and asserts the
   hash - and it does that precisely so that a *different* ROM at that path is caught
   here rather than being decoded as if it were Redux.

Run:  python3 testing/test_owmap_conformance.py

---

    python3 testing/test_owmap_conformance.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once

## Why this still matters

Cited by production code. These comments are where the numbers came from,
so if this script's method is wrong, the constant is wrong too:

- ``zelda/owmap.py`:227` - `testing/test_owmap_conformance.py` uses, and how "the gate is deliberately lenient here" stops
- ``zelda/profile.py`:110` - # decoder is not. testing/test_owmap_conformance.py pins all 45 failing screens; this file asserts

## See also

- [`test_owmap_gate.py`](test_owmap_gate.md)
- [`test_geometry_redux.py`](test_geometry_redux.md)

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
