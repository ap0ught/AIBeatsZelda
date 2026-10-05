"""The hole: an unknown cartridge is handed the stock geometry, and nothing says so.

    python3 testing/test_geometry_fallback.py

`zelda/profile.py:156-160` is four lines and they are the whole risk of the next phase:

    geom = GEOMETRY.get(md5)
    prof = Profile(path=p, md5=md5, geometry=geom or GEOMETRY[VERIFIED_ROM_MD5],
                   matched=geom is not None)

A cartridge `GEOMETRY` has never seen gets the **stock** geometry and decodes anyway. That
is deliberate for now (Stage 0a's gate was "no behaviour change"), and it is what makes a
second cartridge possible at all. It is also the failure this file is about, because the
next phase's job is to add a row to `GEOMETRY` for Zelda 1 Redux, and:

  * `matched` is read by **no production code**. Nothing branches on it, so it changes
    nothing about what the engine does.
  * `describe()` - the one function whose whole purpose is to say which cartridge is in
    effect - is called from **zero** places in `zelda/` or any root-level script. The only
    callers are tests and the example in its own docstring.
  * `profile.py:38-39` claimed "`describe()` and every gate run print the md5, so a
    fallback cannot pass unnoticed." That was **false**, and check 1 below was what
    false looked like as a test: the assertion counted the call sites and got zero.

So the failure chain was short and silent. Flip one byte anywhere in the tables, and
`check()` reported 49 of 98 screens decoding, printed it, and exited 0 (check 4). Add a
Redux row with a typo in its md5, and `GEOMETRY.get()` misses it, the fallback fires, and
the engine decodes Redux with stock geometry - with `matched=False` set on an object
nobody reads (checks 3 and 5).

## WHAT CHANGED ON 2026-10-05, AND WHAT THIS FILE NOW HOLDS

`python3 -m zelda.owmap` is a gate. It prints `profile.describe()`, prints **every** failing
screen rather than `diffs[:20]`, and exits non-zero when a decode it should trust comes out
wrong - which for an UNRECOGNISED cartridge means 49 of 98 is a failure, not a different game.
`testing/test_owmap_gate.py` is that gate's test; the Redux row landed the same day and
`testing/test_geometry_redux.py` is that row's test.

So **four of this file's pins fired and were re-measured**, each in the way its own comment
said it would be, and none of the numbers underneath moved:

| was | is |
|---|---|
| check 1: `describe_calls == []` | `describe_calls` is non-empty, and the DEFECT is inverted to match |
| check 1: `matched_reads == []` | non-empty, and inverted - the gate *branches* on `matched` |
| check 3: `len(GEOMETRY) == 1` | 2 rows, asserted to be field-for-field identical |
| check 4: `rep["code"] == 0` | `!= 0`, and the damage below it is unchanged to the cell |

That table is the point of writing the pins at all. Each one said "when this is fixed, this
fires", and each fired on the right thing rather than on a side effect.

## WHAT THIS FILE DOES NOT DUPLICATE

`testing/test_profile.py` and `testing/test_cartridge_identity.py` already cover, and are
not repeated here:

  * an unknown md5 yields `matched is False` and the stock geometry object
    (test_cartridge_identity checks 1, 6; test_profile `test_two_cartridges_have_
    different_identities`);
  * `describe()` carries the md5 and the word UNRECOGNISED, and omits `matched` for an
    unrecognised cartridge (test_cartridge_identity check 2; test_profile
    `test_describe_says_which_cartridge_and_whether_it_is_recognised`);
  * `unverified_reason()` names both md5s and is None for stock (test_cartridge_identity
    check 3);
  * `selected_path()` honours a late `ZELDA_ROM` and falls back through
    `_ROM_CANDIDATES` (test_cartridge_identity check 4);
  * `keyed_cache` keys on `(md5, args)` and the store holds one entry per cartridge
    (test_cartridge_identity check 5, test_profile `test_the_cache_does_not_grow_
    without_bound_across_cartridges`);
  * the seven named PRG offsets equal the literals they replaced (test_profile
    `test_geometry_is_looked_up_by_md5`), and no module outside `profile.py` hardcodes a
    PRG offset (test_profile `NoInlinedGeometryRemains`);
  * two cartridges in one process do not share a byte cache (test_profile).

What is left, and what is here: **a dead `GEOMETRY` row is undetectable** (checks 3, 5),
**one `Geometry` field is read by nothing** (check 6), **what a second cartridge actually
changed, byte for byte** (check 7), and **which gates print the cartridge** (check 1, which
now has one).

The extension point (old check 2) was here because nothing exercised it - `GEOMETRY` had one
row and both other test files only ever took the fallback. It is **no longer synthetic**:
Redux has a real row (`testing/test_geometry_redux.py`) and check 2 still installs a
throwaway one to prove the mechanism rather than the row, which is a different claim.

## WHAT IT DOES NOT CLAIM

1. **Nothing here fixes the fallback.** Checks 1 and 6 still pin holes as defects on
   purpose, and both **fail the moment the hole is closed** - the intended signal, the same
   convention `testing/test_ips_patch.py` uses. Do not silence one by editing this file in
   the same change that fixes the code; check 1 shows what closing one looked like on
   2026-10-05, and both of its assertions are now **inverted** rather than deleted, so
   "the gate stopped printing the cartridge" is caught too. Check 6's `room_stride` is
   untouched and still unread.

2. **`dead_rows()` is a rule written here, not a guard that exists.** Check 3 defines it,
   shows it fires on a planted typo, and then asserts it is clean today. Nothing in
   `zelda/` runs it. Until someone calls it from a gate, the clean result is a fact about
   this test run and not about the repository.

3. **The synthetic cartridge is stock with one byte flipped**, not Redux. It is here
   because it is available everywhere: a fresh clone can build it in a second, and it
   exercises the fallback on every machine. Check 7's byte-level comparison is the part
   that needs the real Redux ROM, and it skips loudly without it.

4. **Nothing here runs an emulator**, so nothing here says a wrong decode causes a wrong
   run. It says the decode is wrong, loudly enough to be counted.

Run:  python3 testing/test_geometry_fallback.py
"""

import ast
import contextlib
import json
import os
import subprocess
import sys
from dataclasses import asdict, fields, replace
from pathlib import Path

try:                       # only for check 7b's exhaustive relocation scan; see best_match()
    import numpy as np
except ImportError:        # a fresh checkout has not necessarily run setup_linux.sh
    np = None

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from zelda import owmap, profile                              # noqa: E402
from zelda.emulator import ROM, VERIFIED_ROM_MD5, rom_md5     # noqa: E402

SCRATCH = Path("/tmp/opencode/geometry_fallback")
SCRATCH.mkdir(parents=True, exist_ok=True)

STOCK = Path(ROM)
assert STOCK.exists(), f"no cartridge at {STOCK}; setup_linux.sh puts it back"
stock_md5 = rom_md5(STOCK)
assert stock_md5 == VERIFIED_ROM_MD5, f"roms/ holds {stock_md5}, not the verified cartridge"
STOCK_GEOM = profile.GEOMETRY[VERIFIED_ROM_MD5]

REDUX = Path(os.environ.get("ZELDA_REDUX_ROM")
             or "/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes")
REDUX_MD5 = "1334799bc86881f14d2d19f178af2600"

# Production files, the same set `testing/make_doc.py` treats as production. Root-level
# `*.py` only - `Path(".").glob` does not descend into testing/, so nothing here can
# accidentally count a test as a caller.
PROD = sorted(p for p in Path(".").glob("*.py") if p.parent.name != "testing") + \
    sorted(Path("zelda").glob("*.py"))

# A cartridge nobody has geometry for: stock with ONE byte flipped in the overworld
# column directory, which every decoded screen's column lookup goes through. A different
# md5, same shape, and no dependency on a ROM that may not be present - the same fixture
# idea `testing/test_profile.py:_variant` uses, chosen here because check 4 needs a
# cartridge that decodes visibly wrong.
SYNTH = SCRATCH / "synth_col_dir.nes"
_synth = bytearray(STOCK.read_bytes())
_synth[profile.HEADER + STOCK_GEOM.ow_col_dir] ^= 0xFF
SYNTH.write_bytes(bytes(_synth))
synth_md5 = rom_md5(SYNTH)
assert synth_md5 != stock_md5, "the synthetic cartridge is byte-identical to stock"
assert len(SYNTH.read_bytes()) == len(STOCK.read_bytes()), "the flip changed the file size"

# Every md5 this machine can name, which is what `dead_rows()` below is checked against.
# A key in GEOMETRY that is not in here is a row no cartridge can ever select.
VISIBLE = {stock_md5, synth_md5}
if REDUX.exists() and rom_md5(REDUX) == REDUX_MD5:
    VISIBLE.add(REDUX_MD5)


# =============================================================================================
# 1. DEFECT - `describe()` and `unverified_reason()` have NO production callers, so
#    `profile.py:38-39` ("`describe()` and every gate run print the md5, so a fallback
#    cannot pass unnoticed") is false. Counted with the AST, not by grepping, so that the
#    call in profile.py's own docstring and the unrelated `describe(nodes)` in
#    plan_legs.py are both excluded for the right reason rather than by name.
# =============================================================================================
def call_sites(attr: str, exclude=()) -> list:
    """Every `X.<attr>(...)` CALL in production, as (file:line), via the parsed AST.

    Not a grep. A grep for `describe(` finds the example on `profile.py:3` (inside the
    module docstring) and the unrelated `def describe(nodes)` / `describe(nodes)` pair in
    plan_legs.py, and both of those would make this assert report a caller that does not
    exist. Walking `ast.Call` nodes whose `func` is an `ast.Attribute` named `attr` is the
    question being asked directly, and it cannot produce a false positive - which is the
    direction that would make this assert wrong.
    """
    hits = []
    for path in PROD:
        if path.name in exclude:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            raise AssertionError(f"{path} does not parse, so this count is not trustworthy")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr == attr:
                hits.append(f"{path}:{node.lineno}")
    return sorted(hits)


def bare_call_sites(name: str) -> list:
    """Every bare `name(...)` call in production - the form a `from x import name` takes.

    Needed because `unverified_rom_reason` is imported into replay.py and called as a bare
    name, not as an attribute, so `call_sites("unverified_rom_reason")` does not see it.
    """
    hits = []
    for path in PROD:
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            raise AssertionError(f"{path} does not parse, so this count is not trustworthy")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == name:
                hits.append(f"{path}:{node.lineno}")
    return sorted(hits)


describe_calls = call_sites("describe")
reason_calls = call_sites("unverified_reason")
# `unverified_reason()` is still uncalled, and that stays a DEFECT rather than becoming an assert
# that quietly passes. The same reason as `describe()` above, in the other direction: a reporting
# function nothing calls is a reporting function nobody reads. What it would say - "this is not the
# cartridge run6's fingerprint was computed on" - is exactly what the new gate's exit code encodes
# by other means, so this is not urgent; it is not nothing.
assert reason_calls == [], (
    f"DEFECT: Profile.unverified_reason() has {len(reason_calls)} production call sites - "
    f"{reason_calls}. It is the prose twin of what `replay.verify()` already refuses on, and "
    f"nothing in zelda/ says it.")
emu_reason_calls = sorted(set(call_sites("unverified_rom_reason"))
                          | set(bare_call_sites("unverified_rom_reason")))
matched_reads = []
for path in PROD:
    if path.name == "profile.py":
        continue
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == "matched":
            matched_reads.append(f"{path}:{node.lineno}")
matched_reads = sorted(matched_reads)
# `emulator.unverified_rom_reason` IS called from production - by replay.py, which refuses.
# It is `profile.unverified_reason`, the profile-side twin, that nothing calls. Checked by
# name so the distinction is the point rather than an accident of spelling.
assert emu_reason_calls, (
    "zelda/emulator.py:unverified_rom_reason is called from production (replay.verify) and "
    "is not; if that changed, this file's claim that the PROFILE-side twin is the dead one "
    "needs rechecking")
# CLOSED 2026-10-05. `describe()` had no production caller and this asserted that, with a message
# saying "this check pins the hole and is MEANT to fail once describe() is wired into a gate; when
# it does, delete this assert and say in the commit which gate now prints the md5". It fired on
# `zelda/owmap.py`, and the gate is `python3 -m zelda.owmap`: it prints `profile.describe()` as its
# first line and exits non-zero when a walk it trusts no longer decodes
# (`testing/test_owmap_gate.py` is that file, and it asserts the md5 is on stdout for every
# cartridge).
#
# The assert is not simply deleted - it is inverted, because "describe() has no production caller"
# is now the DEFECT rather than the claim. `profile.py:38-39` says "describe() and every gate run
# print the md5, so a fallback cannot pass unnoticed", and one gate now does; the next one should
# too, and this says so instead of going quiet.
GATES_THAT_PRINT_THE_MD5 = ("zelda/owmap.py",)
assert describe_calls, (
    f"DEFECT: Profile.describe() has {len(describe_calls)} production call sites again - "
    f"{describe_calls or 'none'}. `python3 -m zelda.owmap` used to print it and no longer does, so "
    f"a fallback can pass unnoticed again. profile.py:38-39 claims every gate prints the md5 and "
    f"the only one that did was removed.")
assert {p.split(":")[0] for p in describe_calls} <= set(GATES_THAT_PRINT_THE_MD5), (
    f"describe() is called from {sorted({p.split(':')[0] for p in describe_calls})}, which is not "
    f"in GATES_THAT_PRINT_THE_MD5 = {list(GATES_THAT_PRINT_THE_MD5)}. Add the module there when a "
    f"gate starts printing the cartridge - that list is the record of which ones do.")
assert reason_calls == [], (
    f"DEFECT: Profile.unverified_reason() now has {len(reason_calls)} production call "
    f"site(s) - {reason_calls}. Same convention as the assert above, and still true: it is the "
    f"prose twin of what `replay.verify()` already refuses on, and nothing in zelda/ says it.")
# CLOSED 2026-10-05, and inverted for the same reason as `describe()`. `.matched` was read by
# nothing and the message said "until something branches on it, an unrecognised cartridge and a
# recognised one behave identically". Now `zelda/owmap.py`'s gate branches on it, and the branch is
# the one that matters: an UNRECOGNISED cartridge is a reason to DISTRUST a decode (one flipped byte
# at ow_col_dir gives 49 of 98 and exit 1), while a RECOGNISED second cartridge may disagree with a
# knowledge base walked on the first (53 of 98, exit 0). `testing/test_owmap_gate.py` asserts all
# three directions and breaks each of them.
assert matched_reads, (
    f"DEFECT: `.matched` is read by nothing again ({matched_reads or 'no sites'}). The gate in "
    f"zelda/owmap.py decides leniency on it, and without it an unrecognised cartridge is waved "
    f"through at 49 of 98.")
assert {p.split(":")[0] for p in matched_reads} <= set(GATES_THAT_PRINT_THE_MD5), (
    f"`.matched` is read from {sorted({p.split(':')[0] for p in matched_reads})}, which is not in "
    f"GATES_THAT_PRINT_THE_MD5 = {list(GATES_THAT_PRINT_THE_MD5)}.")
print(f"1. Profile.describe() production call sites: {len(describe_calls)} "
      f"{describe_calls} - the gate in zelda/owmap.py prints it, so profile.py:38-39 is now true "
      f"of one gate rather than of none")
print(f"1. reads of `.matched` outside profile.py: {len(matched_reads)} {matched_reads} - the "
      f"same gate decides leniency on it, and an UNRECOGNISED cartridge now fails rather than "
      f"being reported")
print(f"DEFECT 1. Profile.unverified_reason(): {len(reason_calls)} production call sites. Still "
      f"uncalled; it says in prose what `replay.verify()` refuses on")
print(f"          (emulator.unverified_rom_reason, the refusing twin, has "
      f"{len(emu_reason_calls)}: {emu_reason_calls})")

# =============================================================================================
# 2. THE EXTENSION POINT, which nothing currently exercises. Both existing test files only
#    take the FALLBACK path; neither shows that a second GEOMETRY row is ever selected.
#    A row that could not be selected would pass every test in the repository, so this
#    installs one, for a cartridge whose md5 it names, and shows the engine using it.
# =============================================================================================
@contextlib.contextmanager
def cartridge(path: Path | None):
    """Select `path` as the active cartridge for one block, and put ZELDA_ROM back.

    Needed because every decoder reads the cartridge through `profile.active()`, and the
    synthetic cartridge exists only as a file. Restored in a finally because a failure
    inside the block must not leave this process pointed at a throwaway cartridge.
    """
    saved = os.environ.get("ZELDA_ROM")
    try:
        if path is None:
            os.environ.pop("ZELDA_ROM", None)
        else:
            os.environ["ZELDA_ROM"] = str(path)
        yield
    finally:
        if saved is None:
            os.environ.pop("ZELDA_ROM", None)
        else:
            os.environ["ZELDA_ROM"] = saved


# The geometry that gets its own row: `ow_squares_skip` 12 -> 13, one byte, which slides
# the primary square table and so changes every primary square's four tile ids. It is
# chosen over shifting `ow_col_dir` on purpose. Both are real fields that decoders read,
# but a column directory moved even two bytes makes `_square_tiles` raise IndexError deep
# inside `cells()` rather than produce a different screen - so `ow_col_dir` is a field
# where a small error is loud, and `ow_squares_skip` is one where it is quiet. The decode
# has to move for this check to mean anything, so the quiet field is the right one here.
MOVED = replace(STOCK_GEOM, ow_squares_skip=STOCK_GEOM.ow_squares_skip + 1)
assert asdict(MOVED) != asdict(STOCK_GEOM), "the synthetic row is identical to stock's"
assert MOVED.ow_squares_skip == 13 and STOCK_GEOM.ow_squares_skip == 12, MOVED

# Two paths that `resolve()` has NEVER been asked about, and one that has. This matters
# more than it looks, and both halves are asserted below rather than worked around
# silently:
#   * `resolve()` memoises one Profile per resolved path string and never consults
#     GEOMETRY again, so a path resolved BEFORE the row is installed keeps its fallback
#     Profile for the rest of the process (2b);
#   * `keyed_cache` keys on `(md5, args)` - identity, not geometry - so the decode made
#     before the row was installed is served for the same md5 afterwards until
#     `cache_clear()` (2c).
# Neither is covered by testing/test_profile.py or testing/test_cartridge_identity.py,
# which vary the CARTRIDGE and so never vary the geometry for a given cartridge.
for name in ("fresh_a", "fresh_b", "path_resolved_before_the_row"):
    p = SCRATCH / f"{name}.nes"
    p.write_bytes(SYNTH.read_bytes())
    assert rom_md5(p) == synth_md5, f"{name} is not byte-identical to the synthetic cartridge"
    assert str(p.resolve()) not in profile._by_path, (
        f"this file's premise is broken: {name} is already in profile._by_path, so the row "
        f"installed below cannot be selected for it")
PRE, POST, STALE = (SCRATCH / "fresh_a.nes", SCRATCH / "fresh_b.nes",
                    SCRATCH / "path_resolved_before_the_row.nes")

# The reference answer for screen 0x07 on STOCK, taken on a cold cache before any of the
# synthetic-cartridge experiments below put an entry for this screen in the store. Section
# 2c needs it to tell a keyed cache from an unkeyed one, and it cannot be taken later
# without the cache already holding the wrong entry.
owmap.cells.cache_clear()
owmap.squares.cache_clear()
with cartridge(STOCK):
    reference_stock_cells = owmap.cells(0x07)
assert profile.active().md5 == VERIFIED_ROM_MD5, profile.active().md5

with cartridge(STALE):                      # resolve it NOW, before the row exists
    stale_before = profile.resolve(STALE)
assert stale_before.matched is False, stale_before
assert stale_before.geometry is STOCK_GEOM

with cartridge(PRE):
    fallback_cells = owmap.cells(0x07)      # the fallback answer, no row yet
    assert profile.active().matched is False, "the synthetic cartridge is recognised"
    assert profile.active().geometry is STOCK_GEOM, "not the stock geometry object"

saved_geometry = profile.GEOMETRY
profile.GEOMETRY = {synth_md5: MOVED, VERIFIED_ROM_MD5: STOCK_GEOM}
try:
    with cartridge(POST):
        prof = profile.resolve(POST)
        assert prof.matched is True, (
            "a GEOMETRY row naming this cartridge's md5 was not matched. resolve() reads "
            f"GEOMETRY.get(md5); md5={prof.md5}, keys={sorted(profile.GEOMETRY)}")
        assert prof.geometry is MOVED, "the matched row is not the geometry that was installed"
        assert prof.md5 == synth_md5, prof.md5
        # 2c. The md5-keyed cache was populated for this md5 by the PRE path, so the first
        # call after the row was installed hands back the decode made with the OLD
        # geometry. Correct keying - one cartridge, one entry - and the reason a geometry
        # row added mid-process needs an explicit cache_clear to take effect.
        stale_decode = owmap.cells(0x07)
        owmap.cells.cache_clear()
        matched_cells = owmap.cells(0x07)
    with cartridge(STALE):
        stale_after = profile.resolve(STALE)
finally:
    profile.GEOMETRY = saved_geometry
# The cache now holds exactly one entry for screen 0x07: the matched decode, made for the
# synthetic cartridge. Asking again with STOCK selected must not serve it.
with cartridge(STOCK):
    after_row = owmap.cells(0x07)
assert after_row == reference_stock_cells, (
    "stock's screen 0x07 decoded differently after the synthetic cartridge's decode was "
    "memoised. keyed_cache keys on (md5, args), so two cartridges cannot share an entry; "
    "without the md5 in the key this is exactly what happens - the synthetic cartridge's "
    "answer, made with a geometry that is not stock's, is served to stock.")
# And the pre-row reuse claim, which the previous version of this check asserted on its own
# and which turned out to be VACUOUS: an unkeyed cache satisfies "the second call returned
# the first call's value" just as well as a keyed one. It is kept, because it is true and
# it is the reason a geometry row needs an explicit cache_clear - but the assert above is
# what actually discriminates, and this file would have passed with the md5 removed from
# the key without it.
assert stale_decode == fallback_cells, (
    "the md5-keyed cache did NOT serve the pre-row decode after the row was installed, so "
    "the cache key is no longer (md5, args) - which testing/test_profile.py and "
    "testing/test_cartridge_identity.py would also have to catch, but they vary the "
    "cartridge rather than the geometry so neither of them sees this case")
assert matched_cells != fallback_cells, (
    "installing a GEOMETRY row changed nothing about the decode, so this check is not "
    "actually exercising the extension point - either ow_squares_skip is not read by "
    "cells() or the row was never selected")
# The row IS honoured, and it is honoured for paths resolved after it appeared and not for
# paths resolved before. A long-running process that resolves its cartridge at startup
# therefore keeps the geometry it started with, which is the right answer for a shipped
# process and the wrong one for a test that adds a row mid-run.
assert prof.matched is True and prof.geometry is MOVED, "the matched profile changed"
assert stale_after.matched is False and stale_after.geometry is STOCK_GEOM, (
    "a path resolved BEFORE the row was installed picked it up. resolve() memoises per "
    "path string; if that ever changes, this assert is what notices.")
assert stale_after is stale_before, "resolve() rebuilt a Profile for a cached path"
print(f"2. a GEOMETRY row naming a cartridge's md5 IS selected: matched=True, "
      f"ow_squares_skip {STOCK_GEOM.ow_squares_skip} -> {MOVED.ow_squares_skip}, and screen "
      f"{0x07:02X} decoded differently once the md5-keyed cache was cleared")
print(f"2b. a path resolved BEFORE the row was installed kept matched=False and the stock "
      f"geometry: resolve() memoises one Profile per resolved path and never consults "
      f"GEOMETRY again")
print(f"2c. before cache_clear() the same md5 served the PRE-row decode: keyed_cache keys on "
      f"(md5, args), so a geometry row added mid-process has no effect on an md5 already "
      f"decoded")
print(f"2d. ... and after it, stock's own screen 0x07 still decodes to stock's answer "
      f"({after_row == reference_stock_cells}), which is the assert that would fail if the "
      f"md5 were dropped from the key")


# =============================================================================================
# 3. THE HAZARD, PLANTED: a GEOMETRY row whose md5 is one character wrong is a row that
#    can never be selected, and `resolve()` misses it silently. `dead_rows()` is the rule
#    that would catch it; it is defined HERE, so check 3b is what a guard would look like.
# =============================================================================================
def dead_rows(geometry, md5s) -> list:
    """Rows in `geometry` that no available cartridge has. A row like this is dead: no
    `resolve()` call can ever select it, so adding it changes nothing at all and nothing
    reports that."""
    return sorted(k for k in geometry if k not in md5s)


assert dead_rows(profile.GEOMETRY, VISIBLE) == [], (
    f"DEFECT: profile.GEOMETRY holds a row no available cartridge matches: "
    f"{dead_rows(profile.GEOMETRY, VISIBLE)}. This is exactly what a typo in a future "
    f"Redux row's md5 looks like from inside the process - the row is there, the engine "
    f"still decodes with stock geometry, and nothing says so.")
# THE REDUX ROW LANDED 2026-10-05, so this used to read `assert len(profile.GEOMETRY) == 1` with
# the message "the Redux row is expected to land here; when it does, this file's section 7 and
# testing/test_owmap_conformance.py section C both have to be re-measured". It fired. Both were
# re-measured, and neither number moved, which is the measured fact and not luck: all seven
# `Geometry` offsets are already correct for Redux, so the row is a no-op on the decode.
# `testing/test_geometry_redux.py` asserts that no-op over all 128 screens.
assert len(profile.GEOMETRY) == 2, (
    f"profile.GEOMETRY holds {len(profile.GEOMETRY)} rows: {sorted(profile.GEOMETRY)}. Two are "
    f"expected - stock and Redux - and a third means another cartridge has been added. Say here "
    f"which, and re-measure section 7 and testing/test_owmap_conformance.py section C.")
STOCK_KEY = VERIFIED_ROM_MD5
REDUX_KEY = "1334799bc86881f14d2d19f178af2600"
assert set(profile.GEOMETRY) == {STOCK_KEY, REDUX_KEY}, sorted(profile.GEOMETRY)
# Both rows are the stock geometry, which is why the decode did not move. Asserted rather than
# assumed: a future edit that gives Redux its own offsets has to change this line deliberately.
assert profile.GEOMETRY[REDUX_KEY] == profile.GEOMETRY[STOCK_KEY], (
    "Redux's row is no longer identical to stock's. Every pinned number in "
    "testing/test_owmap_conformance.py section C and in section 7 below was measured with them "
    "identical, so one of those files has to be re-measured before this passes quietly.")
print(f"3.  dead_rows(profile.GEOMETRY, {len(VISIBLE)} visible md5s) = [] - no row is "
      f"dead today; GEOMETRY holds {len(profile.GEOMETRY)} rows (stock and Redux), identical "
      f"field for field, which is why the Redux decode did not move when the row landed")

# 3b. ... and the rule FIRES on a planted typo, in both directions the next phase can make
#     it. `mangle` changes one hex character, which is what a mistyped md5 actually is.
def mangle(md5: str) -> str:
    """One hex character of an md5, changed. Character 0, so it is the first thing anyone
    would retype from a terminal."""
    return ("1" if md5[0] != "1" else "2") + md5[1:]


TYPO_SYNTH, TYPO_REDUX = mangle(synth_md5), mangle(REDUX_MD5)
assert len(set((TYPO_SYNTH, synth_md5))) == 2, "mangle did not change the md5"
planted = {VERIFIED_ROM_MD5: STOCK_GEOM, TYPO_SYNTH: MOVED}
assert dead_rows(planted, VISIBLE) == [TYPO_SYNTH], dead_rows(planted, VISIBLE)
profile.GEOMETRY = planted
try:
    typo_prof = profile.resolve(SYNTH)
finally:
    profile.GEOMETRY = saved_geometry
assert typo_prof.matched is False, (
    "a cartridge with a typo'd GEOMETRY row MATCHED. resolve() is looking somewhere other "
    "than GEOMETRY.get(md5), which would be a different and better failure.")
assert typo_prof.geometry is STOCK_GEOM, (
    "the fallback did not hand back the stock geometry object")
assert typo_prof.md5 == synth_md5 and TYPO_SYNTH not in VISIBLE, (typo_prof.md5,)
# ... and the engine's answer is byte-identical to the answer it gave before the row was
# added, which is the whole hazard: adding a row that does nothing and getting the same
# wrong geometry is indistinguishable from not having tried.
assert profile.GEOMETRY == saved_geometry, "GEOMETRY was not restored"
print(f"3b. a typo'd row ({TYPO_SYNTH[:8]}... vs {synth_md5[:8]}..., one hex character) is "
      f"DEAD: dead_rows() finds it, resolve() does not - matched=False, stock geometry, and "
      f"the decode is unchanged from having no row at all")
if REDUX.exists() and REDUX_MD5 in VISIBLE:
    assert dead_rows({VERIFIED_ROM_MD5: STOCK_GEOM, TYPO_REDUX: MOVED}, VISIBLE) == [TYPO_REDUX], \
        dead_rows({VERIFIED_ROM_MD5: STOCK_GEOM, TYPO_REDUX: MOVED}, VISIBLE)
    print(f"3c. and the same for a typo'd REDUX row ({TYPO_REDUX[:8]}... vs "
          f"{REDUX_MD5[:8]}...): dead_rows() finds it. Nothing in zelda/ runs dead_rows()")

# =============================================================================================
# 4. THE FALLBACK IS NO LONGER SILENT: one flipped byte, half the world model wrong, and the
#    module now EXITS 1. It used to exit 0, which was this file's headline finding, and the
#    assert below used to require `code == 0` on purpose. `testing/test_owmap_gate.py` is the
#    gate's own test and asserts the whole rule; this check keeps the byte-level damage measured
#    here, because the gate's fix must not have changed WHAT the decode gets wrong - only what
#    the module does about it. So `exact`, the per-screen counts and the screen list are all
#    still pinned exactly, and only the exit code moved from 0 to 1.
# =============================================================================================
DRIVER = """
import json, sys
sys.path.insert(0, %r)
from zelda import profile, owmap
prof = profile.active()
n, exact, diffs = owmap.check()
print("ACTIVE_MD5=" + prof.md5)
print("MATCHED=" + ("yes" if prof.matched else "no"))
print("CHECK=" + json.dumps({"n": n, "exact": exact, "bad": {k: c for k, c, _ in diffs}}))
""" % str(ROOT)


def report(rom: Path) -> dict:
    """Two subprocesses, both pointed at `rom` with ZELDA_ROM set.

    The first is `python3 -m zelda.owmap` itself, because the thing being asserted is its
    EXIT STATUS and its output - the finding was that a wrong decode produced exit 0, and it
    now produces 1. The second is the same `check()` behind a driver that reports which
    cartridge it actually read, because a number with no cartridge attached is the exact
    ambiguity this whole project keeps losing hours to (journal 47). The driver still earns
    its place: the module's own output is prose, and these checks want the raw per-screen
    counts as data.
    """
    proc = subprocess.run([sys.executable, "-m", "zelda.owmap"], cwd=ROOT,
                          capture_output=True, text=True,
                          env={**os.environ, "ZELDA_ROM": str(rom)})
    drv = subprocess.run([sys.executable, "-c", DRIVER], cwd=ROOT, capture_output=True,
                         text=True, env={**os.environ, "ZELDA_ROM": str(rom)})
    assert drv.returncode == 0, (drv.returncode, drv.stdout, drv.stderr)
    out: dict = {"md5": None, "matched": None, "n": 0, "exact": 0, "bad": {},
                 "code": proc.returncode, "text": proc.stdout}
    for line in drv.stdout.splitlines():
        if line.startswith("ACTIVE_MD5="):
            out["md5"] = line.split("=", 1)[1]
        elif line.startswith("MATCHED="):
            out["matched"] = line.split("=", 1)[1]
        elif line.startswith("CHECK="):
            out.update(json.loads(line.split("=", 1)[1]))
    return out


rep = report(SYNTH)
assert rep["md5"] == synth_md5, f"the driver read {rep['md5']}, not the ROM it was pointed at"
assert rep["matched"] == "no", rep["matched"]
assert rep["n"] == 98, rep["n"]
assert rep["exact"] == 49, f"one flipped byte at ow_col_dir decodes {rep['exact']}/98, not 49"
assert rep["code"] != 0, (
    f"python3 -m zelda.owmap exited {rep['code']} on a cartridge with half the overworld decoding "
    f"wrong. This used to be the headline finding of this file and it is now the gate: an "
    f"UNRECOGNISED cartridge is a reason to distrust the decode, not to wave it through.")
assert synth_md5 in rep["text"] and "UNRECOGNISED" in rep["text"], (
    f"the module's output does not name the cartridge it decoded, or does not say the geometry "
    f"is a fallback: {rep['text']}")
assert f"98 walked overworld screens, {rep['exact']} decode exactly" in rep["text"], rep["text"]
# It used to print only the first 20 of 49 failing screens, so two thirds of the damage was not on
# the screen and a reader could not tell 49 from 20. All 49 now, and the count is asserted against
# the driver rather than against itself.
assert rep["text"].count("cells differ") == len(rep["bad"]) == 49, (
    f"the module printed {rep['text'].count('cells differ')} per-screen lines for "
    f"{len(rep['bad'])} failing screens; it used to print 20 of them via `diffs[:20]`")
assert sum(rep["bad"].values()) == 11240, sum(rep["bad"].values())
assert len(rep["bad"]) == 49, len(rep["bad"])
assert max(rep["bad"].values()) == 612 and min(rep["bad"].values()) == 40, \
    (max(rep["bad"].values()), min(rep["bad"].values()))
# The damage is byte-for-byte what it was. The gate changed what the module DOES about a bad
# decode, not what the bad decode is - which is the property that makes the previous exit-0
# finding still meaningful as a measurement rather than merely as an anecdote.
assert rep["exact"] == 49 and rep["n"] == 98, (rep["n"], rep["exact"])
print(f"4.  one flipped byte at ow_col_dir ${STOCK_GEOM.ow_col_dir:05X}: {rep['n']} screens, "
      f"{rep['exact']} decode exactly, {len(rep['bad'])} wrong "
      f"({sum(rep['bad'].values())} cells, {min(rep['bad'].values())}..{max(rep['bad'].values())} "
      f"per screen), matched=False - and `python3 -m zelda.owmap` now exits {rep['code']}, "
      f"having reported the damage and returned 0 until 2026-10-05")
print(f"4b. ... and prints all {rep['text'].count('cells differ')} of those failing screens, not "
      f"the first 20 - so nothing the gate reports is hidden by its own truncation")

# =============================================================================================
# 5. A HASH-IDENTICAL COPY OF STOCK IS STILL STOCK. The fallback is keyed on the md5, not on
#    the path and not on the filename, so the second cartridge's ROM does not have to live
#    anywhere in particular - and, read the other way, a Redux build with stock's bytes
#    would be *recognised*, which is worth knowing before anyone compares two files.
# =============================================================================================
COPY = SCRATCH / "a_copy_of_stock_with_a_different_name.nes"
COPY.write_bytes(STOCK.read_bytes())
copy_prof = profile.resolve(COPY)
assert copy_prof.md5 == VERIFIED_ROM_MD5, copy_prof.md5
assert copy_prof.matched is True, "a byte-identical copy of stock is not recognised"
assert copy_prof.geometry is STOCK_GEOM, "a byte-identical copy did not get the stock geometry"
assert copy_prof.path != STOCK and copy_prof.name != STOCK.name, (copy_prof.path, STOCK)
assert copy_prof.unverified_reason() is None, copy_prof.unverified_reason()
assert profile.resolve(SYNTH).matched is False, "the synthetic cartridge is now recognised"
print(f"5.  a byte-identical copy at a different path ({COPY.name}) resolves to md5 "
      f"{copy_prof.md5[:12]}..., matched=True and the stock geometry: identity follows the "
      f"bytes, not the filename")

# =============================================================================================
# 6. DEFECT - `room_stride` is a field of `Geometry` that no module reads, so no second
#    cartridge can vary it. The named-geometry claim of #9 only holds for the fields that
#    are actually consulted, and this says which those are.
# =============================================================================================
readers = {}
for name in (f.name for f in fields(STOCK_GEOM)):
    hits = []
    for path in PROD:
        if path.name == "profile.py":
            continue          # the declaration and the GEOMETY table itself
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            if f"g.{name}" in line or f"geometry.{name}" in line or f".{name}" in line:
                hits.append(f"{path}:{lineno}")
    readers[name] = hits
unread = sorted(n for n, h in readers.items() if not h)
assert unread == ["room_stride"], (
    f"the set of Geometry fields no module reads is {unread}, not ['room_stride']. "
    f"readers: {readers}")
assert STOCK_GEOM.room_stride == 0x80 == 128, hex(STOCK_GEOM.room_stride)
# ... and the literal 0x80 IS inlined in the one module that should be reading it, which is
# how a field ends up unread in the first place. `zelda/profile.py:255` of that literal is
# inside romdata's own stride arithmetic and is not routed through the geometry.
romdata_text = Path("zelda/romdata.py").read_text(encoding="utf-8")
assert "0x80" in romdata_text and "room_stride" not in romdata_text, (
    "romdata.py no longer inlines 0x80, or has started reading room_stride - recheck "
    "which of the two happened")
assert romdata_text.count("+ 0x80") >= 1, "the expected inline stride arithmetic is gone"
print(f"DEFECT 6. {len(STOCK_GEOM.__dataclass_fields__)} fields in Geometry, "
      f"{len(unread)} read by nothing: {unread}. zelda/romdata.py inlines 0x80 instead "
      f"({romdata_text.count('+ 0x80')} sites), so a second cartridge cannot vary the room "
      f"stride even though the field says it can")
print(f"          the {len(STOCK_GEOM.__dataclass_fields__) - len(unread)} read fields: "
      f"{sorted(n for n in readers if n not in unread)}")

# =============================================================================================
# 7. WHAT A SECOND CARTRIDGE ACTUALLY CHANGED, byte for byte. This is the measurement the
#    Redux geometry row is built from, and it corrects one belief worth correcting before
#    anyone spends a day on it: the DUNGEON room tables did not move.
# =============================================================================================
if not (REDUX.exists() and rom_md5(REDUX) == REDUX_MD5):
    print()
    print(f"7.  SKIPPED: no Redux cartridge at {REDUX} (md5 {REDUX_MD5}). The byte-level "
          f"comparison is the one thing here that needs it; every other check in this file "
          f"ran on the synthetic cartridge and on stock.")
    print("all checks passed (Redux comparison skipped)")
    raise SystemExit(0)

stock_prg = profile.prg()
redux_prg = REDUX.read_bytes()[profile.HEADER:]
assert len(stock_prg) == len(redux_prg) == 0x20000, (len(stock_prg), len(redux_prg))

# The offsets as LITERALS, and the geometry fields as what has to agree with them. Both
# halves are needed and the reason is not obvious: `testing/test_profile.py` already pins
# `Geometry.room_tables == 0x18700` and friends, and reading that as sufficient is what
# made this section's counts worthless. The counts are computed at whatever offset the
# geometry names, so moving `room_tables` to 0x18710 moves the measurement with it - and
# because Redux and stock are byte-identical over a 3,493-byte run spanning $18565-$1930A,
# EVERY offset inside that run still reads "0 of 768 bytes differ". The pinned numbers
# stayed green under a break that moved the table 16 bytes. Literals are what make the
# counts mean anything; the geometry assert is what makes the literals the ones in use.
LITERAL_OFFSETS = {
    "ow_effects": 0x18400,
    "ow_layouts": 0x15418,
    "ow_col_dir": 0x19D0F,
    "ow_squares": 0x16970,          # + ow_squares_skip (12) is where the tables start
    "armos": 0x10CB2,
    "room_tables": 0x18700,
    "room_tables_l7_9": 0x18A00,
}
for field, want in LITERAL_OFFSETS.items():
    got = getattr(STOCK_GEOM, field)
    assert got == want, f"Geometry.{field} is ${got:05X}, not ${want:05X}"
IDENTICAL_RUN = (0x18565, 0x1930A)
for field in ("room_tables", "room_tables_l7_9"):
    off = LITERAL_OFFSETS[field]
    assert IDENTICAL_RUN[0] < off and off + 6 * 0x80 < IDENTICAL_RUN[1], (
        f"{field} at ${off:05X} is no longer inside the identical run, so the 0-differ "
        f"measurement below no longer says what it used to")


def differs(off: int, n: int) -> int:
    return sum(1 for a, b in zip(stock_prg[off:off + n], redux_prg[off:off + n]) if a != b)


# (label, PRG offset, byte count) - the byte counts are what the geometry fields MEAN, not
# guesses: six 0x80 screen tables for ow_effects, 256 layouts x 16 bytes, the 16-entry
# column directory, 0x38 + 64 square tiles, 7 + 7 Armos bytes, six 0x80 room sub-tables
# per grid. The OFFSETS come from LITERAL_OFFSETS, not from the geometry, on purpose - see
# the comment there.
REGIONS = [
    ("ow_effects", LITERAL_OFFSETS["ow_effects"], 6 * 0x80),
    ("ow_layouts", LITERAL_OFFSETS["ow_layouts"], 256 * 16),
    ("ow_col_dir", LITERAL_OFFSETS["ow_col_dir"], 32),
    ("ow_squares", LITERAL_OFFSETS["ow_squares"] + 0x0C, 0x38 + 64),
    ("armos", LITERAL_OFFSETS["armos"], 14),
    ("room_tables", LITERAL_OFFSETS["room_tables"], 6 * 0x80),
    ("room_tables_l7_9", LITERAL_OFFSETS["room_tables_l7_9"], 6 * 0x80),
]
# ow_squares is the only field whose literal is not the offset the decoders use: they read
# `ow_squares + ow_squares_skip`, and both halves are pinned.
assert LITERAL_OFFSETS["ow_squares"] + STOCK_GEOM.ow_squares_skip == 0x1697C, hex(0x1697C)
VOLUMETRIC = {
    # region: (differing bytes, region size) - measured 2026-10-02 against REDUX_MD5.
    "ow_effects": (9, 768),
    "ow_layouts": (1092, 4096),
    "ow_col_dir": (32, 32),
    "ow_squares": (6, 120),
    "armos": (2, 14),
    "room_tables": (0, 768),
    "room_tables_l7_9": (0, 768),
}
pct = {}
for label, off, n in REGIONS:
    got, size = differs(off, n), VOLUMETRIC[label][1]
    assert size == n, f"the pinned size for {label} is {size}, the geometry says {n}"
    assert got == VOLUMETRIC[label][0], (
        f"{label}: {got} of {n} bytes differ, the pinned count is {VOLUMETRIC[label][0]}. "
        f"Either the ROM changed or the geometry does not mean what the size says.")
    pct[label] = round(100 * got / n, 2)
    print(f"7.  {label:18s} ${off:05X}..${off + n - 1:05X}  {got:5d}/{n:5d} differ  "
          f"{pct[label]:6.2f}%")
whole = differs(0, len(stock_prg))
assert whole == 18785, whole
assert pct["room_tables"] == 0.0 and pct["room_tables_l7_9"] == 0.0, pct
assert pct["ow_col_dir"] == 100.0, pct
print(f"7.  {'whole PRG':18s} $00000..$1FFFF  {whole:5d}/{len(stock_prg):5d} differ  "
      f"{100 * whole / len(stock_prg):6.2f}%")
print(f"7.  a 0% row is only meaningful against its offset: stock and Redux are byte-identical "
      f"over the {IDENTICAL_RUN[1] - IDENTICAL_RUN[0]}-byte run "
      f"${IDENTICAL_RUN[0]:05X}..${IDENTICAL_RUN[1]:05X}, so every offset inside it also "
      f"reads 0/768")
print(f"7.  FINDING: the dungeon room tables did NOT move. room_tables and "
      f"room_tables_l7_9 are byte-identical at ${STOCK_GEOM.room_tables:05X} and "
      f"${STOCK_GEOM.room_tables_l7_9:05X} (0/768 differ each), so a Redux geometry row "
      f"does not need to move them")
print(f"7.  FINDING: ow_col_dir is 32/32 different and is the cause of the 45 failing "
      f"screens. Its 16 entries still live at ${STOCK_GEOM.ow_col_dir:05X} but they now "
      f"point at ${0x17900:05X}..${0x17DA5:05X} instead of ${0x15BD8:05X}..${0x15F55:05X}")

# 7b. ... and DID any of them relocate? A best-match scan of each region anywhere in the
#     Redux PRG answers it: if a region moved, its own offset scores far below what it
#     scores on stock and some other offset scores much higher. Ties are resolved by taking
#     the LOWEST offset (strict `>` while scanning upward), which is stated here because it
#     matters: ow_col_dir's best match is a 5-way tie at 5/32, and a tie broken the other
#     way would name a different unrelated block and read like a relocation.
def best_match(target: bytes):
    """(identical bytes, offset) for the best-matching window anywhere in the Redux PRG.

    Exhaustive and EXACT: every one of the 131,072 possible offsets is scored. Scanned
    upward with a strict `>`, so a tie resolves to the LOWEST offset - stated because it
    matters: ow_col_dir's best match is a 5-way tie at 5/32, and a tie broken the other
    way names a different unrelated block and reads like a relocation.

    Uses numpy, which `requirements.txt` already declares, because scoring all 131,072
    offsets against a 4,096-byte target is 537 million comparisons and pure Python takes
    about a minute for one region. The implementation is n vectorised passes over the
    whole cartridge - no sampling and no prefilter, because a prefilter here is a trap:
    requiring the first four bytes to match is NOT a sound necessary condition for a high
    score (the best match for ow_col_dir scores 5 while its first four bytes match
    nowhere), and an earlier version of this function did exactly that and reported the
    column directory as having vanished.

    The caller skips the whole section loudly if numpy is missing, rather than quietly
    reporting a smaller search than it claims.
    """
    n = len(target)
    if n == 0:
        return (0, 0)
    assert np is not None, "best_match() called with numpy missing; the caller must skip"
    want = np.frombuffer(bytes(target), dtype=np.uint8)
    hay = np.frombuffer(redux_prg, dtype=np.uint8)
    windows = len(redux_prg) - n + 1
    score = np.zeros(windows, dtype=np.int32)
    for k in range(n):
        score += hay[k:k + windows] == want[k]
    top = int(score.max())
    if top == 0:
        return (0, 0)
    return (top, int(np.argmax(score)))     # argmax is the FIRST maximum: the lowest offset


# (label, offset, length, best match anywhere, where) - the last two measured 2026-10-02.
RELOCATION = [
    ("ow_effects", STOCK_GEOM.ow_effects, 6 * 0x80, 759, STOCK_GEOM.ow_effects),
    ("ow_layouts", STOCK_GEOM.ow_layouts, 4096, 3004, STOCK_GEOM.ow_layouts),
    ("ow_squares", STOCK_GEOM.ow_squares + STOCK_GEOM.ow_squares_skip, 120, 114,
     STOCK_GEOM.ow_squares + STOCK_GEOM.ow_squares_skip),
    ("armos", STOCK_GEOM.armos, 14, 12, STOCK_GEOM.armos),
    ("room_tables", STOCK_GEOM.room_tables, 6 * 0x80, 768, STOCK_GEOM.room_tables),
    ("room_tables_l7_9", STOCK_GEOM.room_tables_l7_9, 6 * 0x80, 768,
     STOCK_GEOM.room_tables_l7_9),
]
if np is None:
    print("7b. SKIPPED, and it is not a small skip: without numpy this check cannot answer "
          "'did this region relocate' exhaustively, and a sampled or prefilted answer would "
          "be worse than none. Install numpy (requirements.txt) and re-run.")
    print("all checks passed (Redux volumes compared; the relocation scan was skipped)")
    raise SystemExit(0)

for label, off, n, want_same, want_where in RELOCATION:
    same, where = best_match(stock_prg[off:off + n])
    assert same == want_same and where == want_where, (
        f"{label}: best match for stock's {n} bytes anywhere in the Redux PRG is "
        f"{same}/{n} at ${where:05X}; the pinned value is {want_same}/{n} at ${want_where:05X}. "
        f"If a region RELOCATED this is where the geometry row has to follow it.")
    print(f"7b. {label:18s} best match anywhere in Redux: {same:5d}/{n:<5d} "
          f"({round(100 * same / n):3d}%) at ${where:05X} - still at the stock offset")

# ow_col_dir is the exception and cannot be found by this scan at all: it is 0/32 against
# itself, so there is no self-match to find, and the best anywhere is 5/32 - the score an
# UNRELATED 32-byte block gets. That is the evidence that its 16 entries were rewritten
# rather than relocated, and it is why "11.8% of the room tables changed" - a number
# produced by comparing 768 bytes at the WRONG offset - reads so much like a relocation.
cd_same, cd_where = best_match(stock_prg[STOCK_GEOM.ow_col_dir: STOCK_GEOM.ow_col_dir + 32])
assert cd_same == 5 and cd_where == 0x01B53, (cd_same, hex(cd_where))
assert differs(STOCK_GEOM.ow_col_dir, 32) == 32, "ow_col_dir is no longer 100% different"
assert stock_prg[STOCK_GEOM.ow_col_dir: STOCK_GEOM.ow_col_dir + 32] != \
    redux_prg[STOCK_GEOM.ow_col_dir: STOCK_GEOM.ow_col_dir + 32], \
    "the two column directories are now equal, so the 45 failing screens are not the column " \
    "directory and this file's diagnosis is wrong"


def col_dir(prg: bytes) -> list:
    cd = STOCK_GEOM.ow_col_dir
    return [0x14000 + ((prg[cd + 2 * k] | prg[cd + 1 + 2 * k] << 8) - 0x8000) for k in range(16)]


s_targets, r_targets = col_dir(stock_prg), col_dir(redux_prg)
assert all(0x14000 <= t <= 0x1A000 for t in s_targets), s_targets
assert s_targets[0] == 0x15BD8 and s_targets[-1] == 0x15F55, [hex(t) for t in s_targets]
assert all(t != 0 for t in r_targets), "Redux's column directory has a zero entry"
# 15 of Redux's 16 entries land in one contiguous block higher up; the 16th (0x16F80) does
# not, and that asymmetry is worth recording rather than rounding away.
block = [t for t in r_targets[:15]]
assert min(block) == 0x17900 and max(block) == 0x17DA5, [hex(t) for t in block]
assert len(set(r_targets) & set(s_targets)) == 0, "Redux reuses a stock column pointer"
print(f"7b. ow_col_dir is the one region that cannot be located this way: 0/32 against "
      f"itself, best anywhere {cd_same}/32 at ${cd_where:05X} (what an unrelated block "
      f"scores). Its 16 entries are still AT ${STOCK_GEOM.ow_col_dir:05X} and were "
      f"rewritten")
print(f"7c. the entries they hold: stock ${s_targets[0]:05X}..${s_targets[-1]:05X}, Redux "
      f"${min(block):05X}..${max(block):05X} for the first 15 and ${r_targets[15]:05X} for "
      f"the 16th; no entry is shared with stock")

print("all checks passed")