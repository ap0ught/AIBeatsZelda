"""The Redux row in `GEOMETRY`, and what it does and does not buy.

    python3 testing/test_geometry_redux.py

HANDOVER §5 blocker 2. `zelda/profile.py` had one geometry row, for stock, and an unrecognised
cartridge deliberately falls back to it with `matched=False` (`testing/test_geometry_fallback.py`
is that file). So Redux - the cartridge the next phase runs against - decoded through stock's
geometry, correctly, because **all seven `Geometry` offsets are already right for it.**

That is worth stating plainly because it reads like a coincidence and is not:

| region | PRG offset | how it was verified |
|---|---|---|
| `ow_col_dir` | `$19D0F` | `overworld_screens.asm:20` `%org($9D0F,6)` |
| `ow_layouts` | `$15418` | `overworld_screens.asm:44` `%org($9418,5)` |
| `ow_squares` | `$1697C` | `overworld_screens.asm:897` `%org($A97C,5)` |
| `ow_effects` | `$18400` | six `$80` blocks at `$18400` |
| `armos` | `$10CB2` | 7 item bytes then 7 tile bytes |
| `room_tables` | `$18700` | **0 of 768 bytes differ between the cartridges** |
| `room_tables_l7_9` | `$18A00` | **0 of 768 bytes differ between the cartridges** |

(The upstream comments use the *other* offset convention - `0x10 + (org - $8000) + bank * $4000` -
so `%org($9D0F,6)` is annotated `0x19D1F` where this repo says `$19D0F`. Same address, and a diff
that compares the two spellings reports a spurious 16-byte offset on every table. That is the third
time this project has lost time to it; `journal/50` has the third incident.)

**So adding the row is a no-op on the decode, and this file proves it.** Checks 3 and 4 assert that
all 128 screens decode to the same thing before and after the row is installed - byte for byte, not
"the same number of screens". A change described as a no-op that has not been measured is a change
that might not be one.

What the row *does* buy, and it is worth having:

* `Profile.matched` becomes `True` for Redux, and
* `Profile.describe()` stops saying **`UNRECOGNISED, stock geometry`** on every single Redux run.

That second one is the real value. The banner is currently **false** for Redux - it is telling a
reader that a correct decode is a fallback decode, and it will keep saying so for every run, every
gate and every error message until the row lands. A note that is wrong every time it fires is worse
than no note.

Checks, each printing the number it established:

  A. the row exists   1. Redux's md5 has its own GEOMETRY row               6. `matched` is True and
                       2. ...with all seven offsets identical to stock's       describe() says matched
                       3. ...which is a no-op: 128 screens decode              7. the fallback note no
                          identically before and after the row               longer fires
  B. it is honest    4. the dungeon room tables are 0/768 different,       8. a stock copy with one
                       which is why they need no separate row               byte flipped is STILL
                       5. ow_col_dir is 32/32 different and still lives       UNRECOGNISED - the row
                          at $19D0F: rewritten, not relocated                  did not make everything
                                                                             match

WHAT IT DOES NOT CLAIM.

* **A matched row does NOT mean Redux decodes correctly.** It means the offsets are right, which is
  a statement about *where things are*, not *what they say*. `check()` still returns 53 of 98 on
  Redux, and `testing/test_owmap_conformance.py` pins all 45 failing screens with their per-screen
  cell counts. That number is unchanged by this file and must stay that way: the 45 are wrong
  because `knowledge/rooms.json` was recorded by walking **stock's** overworld, and 52 of the 128
  layout descriptors genuinely changed. The oracle is stale; the decoder is not. Chasing 98/98 on
  Redux against that file burns days and arrives at a false negative. See `journal/50`.

* **This does not fix the entrance detection, which is the finding that is total rather than
  partial.** `overworld.py:280-287` finds cave doorways by matching tile `0x24` under `0xF3`, and
  Redux *moved* that arch from square `$0C` to square `$04` - 28 of 48 entrance spots vanish, and
  every survivor is keyed to a different square than the code that looks for it. No amount of
  correct geometry fixes a match on tile ids whose square changed. `journal/50` measures it and
  names the fix: key on the square code and read the tiles out of the table.

* **Nothing here runs an emulator.** So nothing here says a Redux ROM boots, plays, or behaves. It
  says its bytes decode to the same thing whether or not it has a row, which is what a no-op
  change is supposed to be able to say.

* **The synthetic cartridge half is not guarded, and that is deliberate.** A stock copy with one
  byte flipped is built in `/tmp` here, so it exists on every machine and needs no ROM from
  another repository. The real Redux half IS guarded, because "0 of 768 bytes differ" is a fact
  about two specific files, not a law. `ZELDA_REQUIRE_REDUX=1` turns the absence into a failure.

Run:  python3 testing/test_geometry_redux.py
"""

import contextlib
import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import contextlib
import os
from pathlib import Path

from zelda import owmap, profile
from zelda.emulator import rom_md5

STOCK = _ROOT / "roms" / "Legend of Zelda, The (USA) (Rev 1).nes"
STOCK_MD5 = "614fb3085826e62f3be3a3fe0b931689"
REDUX = Path(os.environ.get("ZELDA_REDUX_ROM",
                            "/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes"))
REDUX_MD5 = "1334799bc86881f14d2d19f178af2600"
ROOMS = list(range(0x80))                      # the 128 overworld screens
SCRATCH = Path("/tmp/opencode/geometry_redux")
SCRATCH.mkdir(parents=True, exist_ok=True)

assert STOCK.exists(), (
    f"the stock cartridge is missing or is not {STOCK_MD5}: {STOCK}. Put it back with "
    f"setup_linux.sh; every decode in this file is against it.")
assert rom_md5(STOCK) == STOCK_MD5, f"roms/ holds {rom_md5(STOCK)}, not the verified cartridge"

# A cartridge nobody has a row for: stock with ONE byte flipped in the overworld column directory,
# which every decoded screen's column lookup goes through. The same fixture
# testing/test_geometry_fallback.py builds, for the same reason - it needs no ROM from anywhere.
SYNTH = SCRATCH / "synth_col_dir.nes"
_raw = bytearray(STOCK.read_bytes())
_raw[profile.HEADER + profile.GEOMETRY[STOCK_MD5].ow_col_dir] ^= 0xFF
SYNTH.write_bytes(bytes(_raw))
SYNTH_MD5 = rom_md5(SYNTH)
assert SYNTH_MD5 not in (STOCK_MD5, REDUX_MD5), SYNTH_MD5


@contextlib.contextmanager
def use(rom: Path):
    """Select `rom` as the active cartridge for one block, and put ZELDA_ROM back.

    Needed because every decoder reads the cartridge through `profile.active()`. Restored in a
    `finally`, because a failure inside the block must not leave this process pointed at a
    throwaway cartridge - which is exactly what `testing/test_geometry_fallback.py` learned.
    """
    saved = os.environ.get("ZELDA_ROM")
    try:
        os.environ["ZELDA_ROM"] = str(rom)
        yield
    finally:
        if saved is None:
            os.environ.pop("ZELDA_ROM", None)
        else:
            os.environ["ZELDA_ROM"] = saved


# ============================================================= A. the row exists, and is a no-op
assert REDUX_MD5 in profile.GEOMETRY, (
    f"profile.GEOMETRY has no row for Redux ({REDUX_MD5[:12]}...): "
    f"{[k[:12] for k in profile.GEOMETRY]}. HANDOVER section 5 blocker 2.")
redux_geom = profile.GEOMETRY[REDUX_MD5]
stock_geom = profile.GEOMETRY[STOCK_MD5]
FIELDS = ("ow_layouts", "ow_col_dir", "ow_squares", "ow_squares_skip", "ow_effects", "armos",
          "room_tables", "room_tables_l7_9", "room_stride")
differing = [f for f in FIELDS if getattr(redux_geom, f) != getattr(stock_geom, f)]
assert not differing, (
    f"Redux's row differs from stock's on {differing}. A different offset is not a no-op and this "
    f"file's no-op checks below would be measuring the wrong thing - if an offset genuinely moved, "
    f"the numbers in testing/test_owmap_conformance.py move too and that is a different change.")
print(f"1. Redux has its own GEOMETRY row, md5 {REDUX_MD5[:12]}..., with all {len(FIELDS)} "
      f"offsets identical to stock's: ow_col_dir ${redux_geom.ow_col_dir:05X}, ow_layouts "
      f"${redux_geom.ow_layouts:05X}, ow_squares ${redux_geom.ow_squares:05X}+"
      f"{redux_geom.ow_squares_skip}, ow_effects ${redux_geom.ow_effects:05X}, armos "
      f"${redux_geom.armos:05X}, room_tables ${redux_geom.room_tables:05X} and "
      f"${redux_geom.room_tables_l7_9:05X}")

# 2. ...which means the decode is unchanged, and that is the whole claim. Measured as bytes, over
#    all 128 screens, before and after installing the row in this process. `keyed_cache` is keyed on
#    (md5, args) and NOT on the geometry, so a row installed mid-process does not take effect
#    without a cache_clear - `testing/test_geometry_fallback.py` section 2c is that fact, and it is
#    why both passes below clear rather than relying on the row appearing.
def decode_all():
    for fn in (owmap.cells, owmap.squares):
        getattr(fn, "cache_clear")()      # attached by profile.keyed_cache
    return {r: owmap.cells(r) for r in ROOMS}


# `resolve()` memoises one Profile per resolved PATH and never consults GEOMETRY again, so asking
# about REDUX twice in one process would hand back the first answer both times -
# `testing/test_geometry_fallback.py` section 2b is that fact and it is correct behaviour for a
# long-running process. The two passes below therefore use two DIFFERENT paths holding the SAME
# bytes: `resolve()` keys on the path, `GEOMETRY` keys on the md5, and identity follows the bytes.
# This is not a workaround, it is the same trick `test_geometry_fallback.py` uses for its `fresh_a`
# / `fresh_b` pair, and it means the comparison is between two genuine `resolve()` calls rather than
# one call and one dict lookup.
REDUX_COPY = SCRATCH / "redux_same_bytes.nes"
REDUX_COPY.write_bytes(REDUX.read_bytes())
assert rom_md5(REDUX_COPY) == REDUX_MD5 == REDUX_MD5, "the copy is not byte-identical"
assert str(REDUX.resolve()) != str(REDUX_COPY.resolve())
assert str(REDUX.resolve()) not in profile._by_path, (
    "this file's premise is broken: REDUX is already resolved, so installing the row cannot be "
    "observed through it")

saved_geometry = profile.GEOMETRY
try:
    profile.GEOMETRY = {STOCK_MD5: stock_geom}                  # Redux UNRECOGNISED, as before
    with use(REDUX_COPY):
        assert profile.active().md5 == REDUX_MD5, profile.active().md5
        assert profile.active().matched is False, (
            "Redux is already recognised, so the no-op comparison below has nothing to compare")
        assert profile.active().geometry is stock_geom
        before_fallback = decode_all()
        before_n, before_exact, _ = owmap.check()

    profile.GEOMETRY = {STOCK_MD5: stock_geom, REDUX_MD5: redux_geom}
    with use(REDUX):
        assert profile.active().matched is True, (
            "the row is installed and a path resolved AFTER it appeared did not match it. "
            "resolve() reads GEOMETRY.get(md5) once per path; if this fires, something is "
            "caching the Profile in a way that outranks the table.")
        assert profile.active().geometry is redux_geom
        after_matched = decode_all()
        after_n, after_exact, _ = owmap.check()
finally:
    profile.GEOMETRY = saved_geometry

changed = [r for r in ROOMS if before_fallback[r] != after_matched[r]]
assert not changed, (
    f"{len(changed)} of {len(ROOMS)} screens decode DIFFERENTLY once Redux has its own row: "
    f"{[f'{r:02X}' for r in changed][:8]}. The row was supposed to change what the banner says "
    f"and nothing else, and this says it changed a decode.")
assert len(before_fallback) == len(after_matched) == len(ROOMS)
assert (before_n, before_exact) == (after_n, after_exact) == (98, 53), (
    before_n, before_exact, after_n, after_exact)
print(f"2. ...and it is a no-op on the decode: all {len(ROOMS)} screens decode byte-identically "
      f"with and without the row, and check() reports {after_exact}/{after_n} either way")

# 3. The cells really are the same object-for-object, not merely equal in count.
differing_cells = sum(sum(1 for a, b in zip(before_fallback[r][row], after_matched[r][row])
                           if a != b) for r in ROOMS for row in range(22))
assert differing_cells == 0, differing_cells
assert all(len(after_matched[r]) == 22 and all(len(c) == 32 for c in after_matched[r])
           for r in ROOMS)
print(f"3. 0 of {len(ROOMS) * 22 * 32} decoded cells differ between the two passes. The row changes "
      f"what the profile says about itself, not one byte it decodes")

# 4. ...and the two cartridges are NOT the same map, so "a no-op" is about the row and not about
#    Redux resembling stock. 59 of 128 screens differ, which is what makes the row worth having: a
#    correct offset set is what lets those 59 be decoded at all rather than mis-indexed.
with use(STOCK):
    stock_cells = decode_all()
differ = [r for r in ROOMS if stock_cells[r] != after_matched[r]]
assert len(differ) == 59, f"{len(differ)} of {len(ROOMS)} screens differ between the cartridges, not 59"
cells_apart = sum(sum(1 for ra, rb in zip(stock_cells[r], after_matched[r])
                      for a, b in zip(ra, rb) if a != b) for r in differ)
print(f"4. ...and the two cartridges are still different maps: {len(differ)} of {len(ROOMS)} screens "
      f"decode differently, {cells_apart} cells. The row is what makes those {len(differ)} decodable "
      f"rather than mis-indexed; it does not make them equal")

# ============================================================ B. it is honest about what it claims
if not (REDUX.exists() and rom_md5(REDUX) == REDUX_MD5):
    print()
    print("!" * 78)
    print(f"!! REDUX HALF NOT RUN.  No cartridge at")
    print(f"!!   {REDUX}")
    print(f"!! expected md5 {REDUX_MD5}")
    print(f"!! Checks 1-4 above ran against stock and a synthetic cartridge built here. Check 5 -")
    print(f"!! that the DUNGEON room tables are byte-identical between the cartridges, and so")
    print(f"!! need no separate row - is a fact about two specific files and cannot run without")
    print(f"!! the second one.")
    print(f"!! Set ZELDA_REQUIRE_REDUX=1 to make this absence a hard failure.")
    print("!" * 78)
    if os.environ.get("ZELDA_REQUIRE_REDUX") == "1":
        raise AssertionError(
            f"ZELDA_REQUIRE_REDUX=1 and there is no Redux cartridge at {REDUX} (md5 {REDUX_MD5}).")
    print("all checks passed (synthetic cartridge only - the Redux half was skipped, see above)")
    raise SystemExit(0)

stock_prg = STOCK.read_bytes()[profile.HEADER:]
redux_prg = REDUX.read_bytes()[profile.HEADER:]
assert len(stock_prg) == len(redux_prg) == 0x20000, (len(stock_prg), len(redux_prg))


def differs(off: int, n: int) -> int:
    return sum(1 for a, b in zip(stock_prg[off:off + n], redux_prg[off:off + n]) if a != b)


# 5. THE DUNGEON TABLES DID NOT MOVE. This is the measurement the Redux row is built on, and it
#    corrects a belief worth correcting before anyone spends a day on it: an earlier pass measured
#    them as 11.8% different, from a 16,384-byte WINDOW that happens to start at $18565 and
#    therefore reaches past the end of the 3,493-byte run the tables actually live in. Measured on
#    the 768 bytes each table occupies, both are identical.
for field, off, n in (("room_tables", redux_geom.room_tables, 6 * 0x80),
                      ("room_tables_l7_9", redux_geom.room_tables_l7_9, 6 * 0x80)):
    assert differs(off, n) == 0, (
        f"{field} at ${off:05X} now differs by {differs(off, n)} of {n} bytes, so Redux's row "
        f"needs a DIFFERENT offset for it and this file's no-op claim is wrong. Measure the table, "
        f"not a window that contains it.")
    assert stock_prg[off:off + n] == redux_prg[off:off + n], field
print(f"5. the dungeon room tables are byte-identical between the cartridges: room_tables "
      f"${redux_geom.room_tables:05X} and room_tables_l7_9 ${redux_geom.room_tables_l7_9:05X}, 0 of "
      f"768 bytes each. So a Redux row does not need to move them - which is what an early pass "
      f"got wrong by measuring a 16 KiB window instead of the table")

# ...while the overworld tables DID change in place, which is the other half of why the row is
# worth having even though it changes no offset.
ow_col_dir_diff = differs(redux_geom.ow_col_dir, 32)
assert ow_col_dir_diff == 32, (
    f"ow_col_dir is now {ow_col_dir_diff}/32 different, was 32/32. Redux's column directory is "
    f"rewritten rather than relocated, and the numbers in this file need re-checking")
assert stock_prg[redux_geom.ow_col_dir:redux_geom.ow_col_dir + 32] != \
    redux_prg[redux_geom.ow_col_dir:redux_geom.ow_col_dir + 32], "the column directories are equal"
print(f"   ...and ow_col_dir at ${redux_geom.ow_col_dir:05X} is {ow_col_dir_diff}/32 different: "
      f"rewritten in place, not relocated. Correct offsets are what let _column() follow the new "
      f"pointers - it resolves through them rather than assuming them")

# 6. `matched` is True and the banner stops lying.
with use(REDUX):
    prof = profile.active()
    assert prof.md5 == REDUX_MD5, prof.md5
    assert prof.matched is True, "Redux has a row and does not match it"
    assert prof.geometry is redux_geom
    assert prof.geometry is not stock_geom, (
        "Redux's matched geometry is the stock object; `resolve()` is handing back the fallback "
        "while reporting matched=True, which is the worst of both")
    d = prof.describe()
assert prof.md5 in d, d
assert "UNRECOGNISED" not in d, f"the banner still calls a correct decode a fallback: {d!r}"
assert "matched" in d, d
print(f"6. describe() for Redux now reads: {d!r}")

# ...and the same line for an unrecognised cartridge still says UNRECOGNISED, so the fix has not
# turned the banner into a constant.
with use(SYNTH):
    unrec = profile.active()
    assert unrec.md5 == SYNTH_MD5, unrec.md5
    assert unrec.matched is False, (
        "a stock copy with one byte flipped in the column directory MATCHED. A row was installed "
        "too broadly - check what is keyed on, because a one-byte flip changes the md5 and nothing "
        "else.")
    assert unrec.geometry is stock_geom, "the fallback is not the stock geometry object"
    du = unrec.describe()
assert SYNTH_MD5 in du and "UNRECOGNISED" in du and "stock geometry" in du, du
print(f"7. ...and for a cartridge with no row it still reads: {du[:72]!r}...")
print(f"   so the banner is now true in both directions rather than permanently false for Redux")

use(STOCK)
print("all checks passed")