# `test_lattice_phase.py`

The room lattice is DERIVED from where the playfield is, not written down as y ≡ 5 (mod 8).

    python3 testing/test_lattice_phase.py

HANDOVER §5 blocker 4. `zelda/owroute.py:29` read:

    YS = range(61, 222, 8)          # "hardcoded to y ≡ 5 (mod 8)"

and three other sites assumed the same phase: `overworld.py:462` `Y_PHASE = [5]`, and
`set_phase(s.y if s.mode == 9 else 5)` at `overworld.py:831` and `head.py:126`. `overworld.py`
derives the phase at runtime with `set_phase()`; `owroute.YS` did not, so the whole router lattice
was pinned to one number, and the concern was that Redux's phase might be 3.

**Both halves of that concern resolve, and neither resolution is "it is 3".**

**1. The 61 is not a fact about phase 5. It is `PLAY_TOP - 3`.** Link's 16x16 body box starts
3 px below his RAM y (`overworld.py:287`, `box_cells`), the playfield starts at `PLAY_TOP = 64`,
and the overworld is 22 rows of 8 px. So the lattice of y values where the box's top edge lands on
a row boundary is `range(PLAY_TOP - 3, PLAY_TOP + 22*8 - 19 + 1, 8)` — and that is *character for
character* `range(61, 222, 8)`. The phase 5 is `(PLAY_TOP - 3) % 8 == 5`: a **consequence** of
where the playfield begins, not a separate constant that happened to agree.

Which means the question is not "what is Redux's phase" but "is `PLAY_TOP` still 64 there" — one
fact about one constant, and `PLAY_TOP` is already named in one place and read from there by five
call sites. Deriving the lattice makes that the whole of it.

**2. The Redux start-y argument is refuted, and it was never evidence.** journal/50 recorded
Link's start position as (104, 51) on Redux against (112, 47) on stock, and observed 51 ≡ 3 (mod 8)
against the router's 5. That reasoning does not hold, for a reason visible without a walk:

    51 < PLAY_TOP (64)   and   47 < PLAY_TOP (64)

Both start positions are **above the playfield** — they are on the title/start screen, where the
room lattice does not exist. Stock's own start y is **47 ≡ 7 (mod 8)**, which is neither 5 nor 3:
if a start position could settle the phase, stock's would already contradict the code that works.
It does not, because it is not on the lattice. `set_phase()` snaps on entering a room for exactly
this reason, and journal/50 said so; the hypothesis survived into the handover because nothing had
checked the arithmetic.

The byte pair is in the cartridge, which is a nice confirmation that both numbers were read
somewhere real: `68 33` (104, 51) occurs at `$18DA8` **identically in both cartridges**, and
`70 2F` (112, 47) occurs nowhere in stock. So the reported coordinates are not stored as a pair at
all — they were read from a run — and $18DA8 is a coincidental hit inside an unrelated table
($18D00..$18E00 is 0/256 different between the cartridges). *A byte pair that occurs in both
cartridges at the same offset is not a fact about either of them.*

Checks, each printing the number it established:

  A. it is derived    1. `range(PLAY_TOP-3, ..., 8)` == the literal that was there  5. the phase is
                       2. 21 lattice points, y from 61 to 221, step 8                 (PLAY_TOP-3)%8
                       3. ...and the LAST one is exactly the vertical bound            = 5, and nothing
                       4. every lattice y puts the box top on a row boundary            else
                       6. every lattice y keeps the box inside the playfield
  B. the phase       7. `set_phase` on a lattice y is the identity (it does not move  8. Redux's
     is a function      a point that was already snapped)                               start y is
                       9. the three sites that assumed 5 read one constant now           ABOVE the
                                                                                        playfield, so
                                                                                        its mod 8 is not
                                                                                        evidence
  C. the refutation 10. stock's start y 47 is ≡ 7 (mod 8) - the working code's own     11. the byte
                                                                                        pair is in
                                                                                        BOTH at the
                                                                                        same offset

WHAT IT DOES NOT CLAIM.

* **`PLAY_TOP` has not been measured on Redux.** This file derives the lattice from it, which is
  the whole change, and leaves the value at 64. If Redux moved the playfield the derivation
  produces a confidently wrong lattice rather than a wrong literal - which is better, because there
  is now exactly ONE constant to re-measure and the failure names itself. **One Redux walk settles
  it**: read `PLAY_TOP` from the screen layout, or equivalently read Link's y standing on the first
  room row and take `% 8`.

* **Nothing here runs an emulator.** So nothing here says Redux's lattice is 5, or 3, or anything.
  It says the constant is derivable, that the start-position argument for "3" does not survive
  arithmetic, and that stock's behaviour is byte-identical either way - which check 12 asserts
  over all 128 screens.

* **A phase of 5 for stock is a MEASUREMENT, not a derivation, and this file does not pretend
  otherwise.** The derivation reproduces the measured value, which is why the derivation is
  trustworthy here; that it reproduces one measurement is not a proof about a second cartridge.

* **The 3 px body offset and the 19 px bottom are also named constants now**, so all five inputs
  to the lattice are in one place. They were `3` and `19` as literals inside `box_cells` and three
  other expressions; nothing else changed.

Run:  python3 testing/test_lattice_phase.py

---

    python3 testing/test_lattice_phase.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once

## Why this still matters

Cited by production code. These comments are where the numbers came from,
so if this script's method is wrong, the constant is wrong too:

- ``zelda/overworld.py`:49` - separate constant - see `testing/test_lattice_phase.py`, which derives it and refutes the

## See also

- [`test_owroute_keyed.py`](test_owroute_keyed.md)

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
