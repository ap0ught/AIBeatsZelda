"""The room lattice is DERIVED from where the playfield is, not written down as y ≡ 5 (mod 8).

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
"""

import contextlib
import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import os
from pathlib import Path

from zelda import overworld, owroute, profile
from zelda.emulator import rom_md5

STOCK = _ROOT / "roms" / "Legend of Zelda, The (USA) (Rev 1).nes"
STOCK_MD5 = "614fb3085826e62f3be3a3fe0b931689"
REDUX = Path(os.environ.get("ZELDA_REDUX_ROM",
                            "/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes"))
REDUX_MD5 = "1334799bc86881f14d2d19f178af2600"
ROOMS = list(range(0x80))

# The five inputs, all named in `zelda/overworld.py` now. These are the numbers the lattice is a
# function of, and check 1 says the lattice is exactly their function.
PLAY_TOP = overworld.PLAY_TOP          # where the playfield starts, 64
BOX_TOP = overworld.BOX_TOP            # px from RAM y to the top of Link's body box, 3
BOX_BOT = overworld.BOX_BOT            # ...to the bottom of it, 19
COLS, ROWS = overworld.COLS, overworld.ROWS
THE_LITERAL = list(range(61, 222, 8))  # what owroute.py used to say


@contextlib.contextmanager
def use(rom: Path):
    saved = os.environ.get("ZELDA_ROM")
    try:
        os.environ["ZELDA_ROM"] = str(rom)
        yield
    finally:
        if saved is None:
            os.environ.pop("ZELDA_ROM", None)
        else:
            os.environ["ZELDA_ROM"] = saved


def derived_ys() -> list:
    """The lattice, from the geometry and nothing else."""
    return list(range(PLAY_TOP - BOX_TOP, PLAY_TOP + ROWS * 8 - BOX_BOT + 1, 8))


# ================================================================ A. it is derived, not written
assert overworld.PLAY_TOP == 64, overworld.PLAY_TOP
assert (overworld.BOX_TOP, overworld.BOX_BOT) == (3, 19), (overworld.BOX_TOP, overworld.BOX_BOT)
assert (COLS, ROWS) == (32, 22), (COLS, ROWS)
assert derived_ys() == THE_LITERAL, (
    f"the derivation gives {derived_ys()}, not the literal {THE_LITERAL}. If these disagree then "
    f"one of them is describing a different geometry and the claim that 61 is PLAY_TOP-3 is false.")
print(f"A1. range(PLAY_TOP-BOX_TOP, PLAY_TOP+ROWS*8-BOX_BOT+1, 8) with "
      f"({PLAY_TOP},{BOX_TOP},{ROWS},{BOX_BOT}) == range(61,222,8), the literal that was there - "
      f"character for character, all {len(THE_LITERAL)} values")

# And the pair both ways, as a SET: `range` objects compare by identity, so `YS == THE_LITERAL` is
# False forever and would be a dead assertion that also happens to be the wrong shape. This one is
# load-bearing: a `+ 2` on the upper bound of `room_ys()` - the off-by-one that turns the lattice
# into an evenly spaced list with one point too many - still produces `range(...)`, still has the
# right first point and the right step, and passes every start/step check above. Comparing the whole
# 21-element list is the only check here that notices.
assert list(owroute.YS) == THE_LITERAL, (
    f"the derived lattice is {list(owroute.YS)}, not the {len(THE_LITERAL)} values that were "
    f"written down: {THE_LITERAL}. The start point and the step can both be right while the LAST "
    f"point is out by one, which is what a `+ 2` on the upper bound does.")
assert len(THE_LITERAL) == 21, len(THE_LITERAL)
assert THE_LITERAL[0] == 61 and THE_LITERAL[-1] == 221, (THE_LITERAL[0], THE_LITERAL[-1])
assert owroute.YS.start == 61 and owroute.YS.stop == 222 and owroute.YS.step == 8, (
    owroute.YS.start, owroute.YS.stop, owroute.YS.step)
assert max(owroute.YS) == 221, max(owroute.YS)
print(f"A2. owroute.YS is {len(THE_LITERAL)} points from {THE_LITERAL[0]} to {THE_LITERAL[-1]} "
      f"step 8, unchanged: {list(owroute.YS) == THE_LITERAL}")

# 3. The last lattice point is EXACTLY the vertical bound, which is why the guard that checks it is
#    dead code (test_owroute_cartridge.py check (a) proves that independently).
assert THE_LITERAL[-1] + BOX_BOT == PLAY_TOP + ROWS * 8 == 240, (THE_LITERAL[-1] + BOX_BOT, 240)
assert PLAY_TOP + ROWS * 8 == 240, (PLAY_TOP, ROWS)
print(f"A3. the last lattice y {THE_LITERAL[-1]} + BOX_BOT {BOX_BOT} == "
      f"PLAY_TOP {PLAY_TOP} + ROWS {ROWS}*8 == 240 exactly - so `y + {BOX_BOT} > 64 + 176` in "
      f"`free()` is the test `240 > 240`, which is why it cannot fire")

# 4. THE ACTUAL CLAIM, checked at every point rather than asserted about: for each lattice y, the
#    box's top edge lands on an 8 px row boundary and its bottom edge inside the playfield. This is
#    what "y ≡ phase" MEANS, and it is checkable without an emulator because `box_cells` is the
#    code that consumes it.
off_lattice = []
for y in owroute.YS:
    top = y + BOX_TOP - PLAY_TOP
    if top % 8 or top < 0 or y + BOX_BOT > PLAY_TOP + ROWS * 8:
        off_lattice.append(y)
assert not off_lattice, off_lattice
# ...and the converse, which is what makes it a lattice rather than a lucky list: the y values
# immediately either side of a lattice point do NOT put the box top on a boundary.
between = [y for y in range(THE_LITERAL[0] - 4, THE_LITERAL[-1] + 5)
           if y not in set(THE_LITERAL) and (y + BOX_TOP - PLAY_TOP) % 8 == 0]
assert not between, between
print(f"A4. all {len(list(owroute.YS))} lattice points put Link's box top on an 8 px row boundary "
      f"and his box bottom inside the playfield, and NOT ONE of the y values between them does - so "
      f"this is the lattice and not a list that happens to be evenly spaced")

# 5. The phase, as a consequence rather than a constant.
phase = (PLAY_TOP - BOX_TOP) % 8
assert phase == 5, phase
assert all(y % 8 == phase for y in owroute.YS), [y for y in owroute.YS if y % 8 != phase]
print(f"A5. the phase is (PLAY_TOP - BOX_TOP) % 8 = ({PLAY_TOP} - {BOX_TOP}) % 8 = {phase}, and "
      f"every lattice point is ≡ {phase} (mod 8). The `5` is an arithmetic consequence, not a "
      f"separate constant")

# 6. ...and `set_phase` is the identity on it, which is the property that makes one constant enough.
from zelda.overworld import set_phase, snap, Y_PHASE    # noqa: E402

moved = []
for y in owroute.YS:
    before = Y_PHASE[0]
    set_phase(y)
    if Y_PHASE[0] != before or snap(120, y) != (120, y):
        moved.append(y)
set_phase(5)
assert not moved, moved[:8]
assert len({y % 8 for y in owroute.YS}) == 1, "the lattice is not one residue class"
print(f"A6. set_phase() on any lattice point leaves Y_PHASE at {phase} and snap() returns the point "
      f"unchanged: the lattice and the phase function agree, so one constant names both")

# ============================================ B. no behaviour change on the verified cartridge
# 7/8. The stock gate: identical walkability over every screen, against a cold decode. If deriving
#      the lattice had moved a single point, every screen's `free()` set would differ.
from zelda import owmap                        # noqa: E402


def clear():
    for fn in (owmap.cells, owmap.squares, owroute.free, owroute._kb):
        getattr(fn, "cache_clear")()           # attached by profile.keyed_cache


with use(STOCK):
    clear()
    stock_free = {room: owroute.free(room, False) for room in ROOMS}
    for room in ROOMS:
        assert stock_free[room] == getattr(owroute.free, "__wrapped__")(room, False), room
total = sum(len(v) for v in stock_free.values())
assert total == 32725, f"stock's overworld lattice is {total} free points, not 32725"
print(f"B1. STOCK UNCHANGED: {len(ROOMS)} screens, {total} free lattice points, every one equal to "
      f"`free.__wrapped__` with a cold cache. Deriving YS changed no walkability set")

# ==================================================== C. the refutation of the "Redux phase 3" idea
# Redux's reported start position, from journal/50 quoting zelda1-redux's PRG1-PORT.md:112-113.
REDUX_START = (104, 51)
STOCK_START = (112, 47)
assert REDUX_START[1] < PLAY_TOP and STOCK_START[1] < PLAY_TOP, (
    f"a start y of {REDUX_START[1]} / {STOCK_START[1]} is now inside the playfield, so the "
    f"refutation below does not apply and the start position IS lattice evidence. Re-derive it.")
print(f"C1. Redux's reported start y {REDUX_START[1]} and stock's {STOCK_START[1]} are both ABOVE "
      f"PLAY_TOP {PLAY_TOP} - they are on the start screen, where the room lattice does not exist. "
      f"So {REDUX_START[1]} % 8 == {REDUX_START[1] % 8} says nothing about the phase")

# 9. The decisive check, and it is arithmetic rather than argument: stock's OWN start y is neither
#    5 nor 3, and stock's phase demonstrably IS 5. If a start position settled the phase, the
#    working code would already be wrong.
assert STOCK_START[1] % 8 == 7, STOCK_START[1] % 8
assert STOCK_START[1] % 8 not in (phase, REDUX_START[1] % 8), (
    "stock's start y now agrees with the phase, which would mean the two start positions were "
    "comparing like with like and the refutation needs redoing")
print(f"C2. stock's start y {STOCK_START[1]} is ≡ {STOCK_START[1] % 8} (mod 8) - neither the "
      f"router's {phase} nor Redux's {REDUX_START[1] % 8} - while stock's phase demonstrably IS "
      f"{phase}. A start position that cannot contradict the working code is not evidence about it")

# 10. ...and `set_phase` exists precisely because the phase has to be established from a position
#     ON the lattice, which is why the overworld derives it and the router now derives it too.
import inspect        # noqa: E402

src = inspect.getsource(overworld)
assert "Y_PHASE = [5]" not in src, (
    "overworld still hardcodes Y_PHASE = [5]; the derivation has not been threaded through")
head_src = (_ROOT / "zelda" / "head.py").read_text(encoding="utf-8")
assert "else 5)" not in head_src, (
    "head.py still passes a literal 5 to set_phase; the derivation has not been threaded through")
n_src = (_ROOT / "zelda" / "overworld.py").read_text(encoding="utf-8")
assert "else 5)" not in n_src, (
    "overworld.py still passes a literal 5 to set_phase; the derivation has not been threaded through")
print(f"C3. all three sites that assumed the phase read the derived value: Y_PHASE is "
      f"{Y_PHASE!r}, head.py and overworld.py pass ROOM_Y_PHASE rather than a literal, and "
      f"`set_phase` is still the runtime hook for cellars (mode 9), which is genuinely measured "
      f"rather than derived")

# 11. The byte-pair check, which is worth having because it is the kind of thing that looks like
#     corroboration and is not.
stock_prg = STOCK.read_bytes()[profile.HEADER:]
redux_prg = REDUX.read_bytes()[profile.HEADER:] if REDUX.exists() else None
assert stock_prg, "no PRG"
pair = bytes(REDUX_START)
at_redux = [i for i in range(len(stock_prg) - 1) if stock_prg[i:i + 2] == pair]
at_redux_in_redux = None
if redux_prg is not None and rom_md5(REDUX) == REDUX_MD5:
    at_redux_in_redux = [i for i in range(len(redux_prg) - 1) if redux_prg[i:i + 2] == pair]
    assert at_redux == at_redux_in_redux, (at_redux, at_redux_in_redux)
    # $18DA8 is 168 bytes PAST the end of room_tables ($18700..$18D00), in a window that is
    # 0/256 bytes different between the cartridges. A byte pair at the same offset in both files
    # is a property of neither of them.
    assert at_redux == [0x18DA8], at_redux
    window = sum(1 for a, b in zip(stock_prg[0x18D00:0x18E00], redux_prg[0x18D00:0x18E00]) if a != b)
    assert window == 0, window
    stock_pair_hits = [i for i in range(len(stock_prg) - 1)
                       if stock_prg[i:i + 2] == bytes(STOCK_START)]
    print(f"C4. the byte pair {pair.hex(' ')} = ({REDUX_START[0]},{REDUX_START[1]}) occurs at "
          f"${at_redux[0]:05X} in BOTH cartridges, and $18D00..$18E00 differs "
          f"{window}/256 bytes between them - so that offset is a coincidental hit in an "
          f"unrelated table, not a stored start position. ({STOCK_START[0]},{STOCK_START[1]}) "
          f"= {bytes(STOCK_START).hex(' ')} occurs {len(stock_pair_hits)} times in stock")
else:
    print(f"C4. the byte pair {pair.hex(' ')} = ({REDUX_START[0]},{REDUX_START[1]}) occurs "
          f"{len(at_redux)} times in stock; the cross-cartridge check needs {REDUX} (md5 "
          f"{REDUX_MD5}), which is not on this machine, so it is skipped loudly")

print("all checks passed")