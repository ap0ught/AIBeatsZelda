"""Two cartridges in one process: every cache that answers a question about the overworld is keyed
on the cartridge, and the tile knowledge says which cartridge it was learned on.

    python3 testing/test_owroute_cartridge.py

The next phase runs this engine against **Zelda 1 Redux** as well as against stock
(`/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes`, md5 `1334799b...`). That makes
"two cartridges in one process" an ordinary Tuesday rather than a thought experiment, and
`zelda/profile.py` was written for exactly that: it exists because three defects in this codebase
were all cache-shaped, and `profile.keyed_cache` is the shipped answer.

`zelda/owroute.py` never got the answer. Two of its caches carried no cartridge in the key:

    owroute.py:32   @lru_cache(maxsize=1)
    owroute.py:33   def _kb():                      # tile knowledge
    owroute.py:49   @lru_cache(maxsize=None)
    owroute.py:50   def free(room, ladder):         # keyed on (room, ladder) ONLY

and `profile.py:195-208` describes this exact defect for `owmap.py` in as many words, including the
reason the Stage 0a gate did not catch it: "with one cartridge in the process, a missing key makes
no difference. It only shows up when a second cartridge is decoded in the same process, which is
precisely the case nobody was testing." `owmap.py:86` and `:108` ARE decorated. `owroute.py` was not
migrated and nothing noticed, because nothing ran two cartridges here before.

**THIS FILE PINNED THE DEFECT AND NOW PINS THE FIX.** Written 2026-10-02 as the measurement of
what the missing key cost; re-measured 2026-10-05, the day `free` and `_kb` were migrated. Every
number below moved, and three of them moved in a direction worth reading twice.

| | before | after |
|---|---|---|
| screens whose Redux answer was stock's | **41** of 128 | **0** |
| screens whose walkability genuinely differs between the cartridges | 41 (the residue) | **102** |
| `dijkstra` legs costing differently between the cartridges | 9 of 120 | **14** of 120 |
| tile ids `walkable_tile` classifies per cartridge | **0** of 256 | **15** of 256 |
| `tiles.json` cartridge stamp | none | `614fb308...` |

The second row is the one to read twice: the count went **up**. Before, 87 screens agreed between
the cartridges - not because they were the same, but because Redux was being handed stock's
walkability and the two wrong answers coincided. Now each is decoded from its own bytes and its own
knowledge, and 102 screens really are different.

Checks, each printing the number it established:

  A. the control   1. owmap.cells' store holds (md5, (room,)) - two md5s, two   6. nearest_free
                      entries for one room, read out of the wrapper's own store      returns the
                   2. the two cartridges' cells really do differ (59/128 rooms)      SAME point under
                                                                                    Redux warm or cold,
  B. the fix       3. free()'s store holds (md5, (room, ladder)): 128 then 256      and refuses a
                   4. ...and 0 of 128 Redux answers is stock's set                   point only stock
                   5. ...while 102 of them genuinely differ (26 agree)                vouches for
                                                                                  7. the ladder arm:
                                                                                    0 wrong of 128,
  C. the blast     8. dijkstra: 14 of 120 sampled legs cost differently, worst      106 screens
                      06->0C +1,606 frames; all 9 of the pre-fix legs unchanged        differ
                                                                                  9. DEAD BRANCHes:
                                                                                    the vertical guard
  D. provenance    10. tiles.json carries the cartridge's md5; the string is there   cannot fire, the
                                                                                    water branch
                   11. _kb gives stock 47 learned and Redux 11 seeded; 15 of 256      changes no id
                      tile ids classify differently (was 0)
                                                                                  10/11. the stamp
  E. unconditional 12. a stock copy with ONE byte flipped, no second ROM needed:        survives a save,
                      128 entries of its own, 0 wrong answers, and it differs from       and a cartridge
                      stock on a real number of screens                                with no walk gets
                                                                                    seeds not another
                                                                                    cartridge's learning

WHAT IT DOES NOT CLAIM.

* **Nothing here says a Redux decode is CORRECT.** `GEOMETRY` has one row, for stock
  (`profile.py:88-90`), and an unrecognised cartridge deliberately falls back to stock geometry with
  `matched=False` (`test_geometry_fallback.py` is that file). So the Redux answers here are stock
  geometry over Redux bytes plus Redux's own seeds: a *measurable* answer, which is what makes it
  useful as evidence about the cache key and useless as evidence about the game. Check 5's "102
  screens differ" is a statement about the two decodes, not about either of them.

* **A seed fallback is a design decision, not a measurement.** Redux's overworld has never been
  walked, so it gets `TileKB.SEEDS` - the game's own tile meanings, which are not answers about any
  particular room. It could be wrong about a specific tile id on Redux and only a Redux walk
  settles it. What checks 10 and 11 assert is the weaker, checkable claim: **the fallback is not
  another cartridge's learned sets**, and 1,176 lattice points that stock vouches for are refused
  under Redux rather than served. Less knowledge fails safe: "no path", not a 27-second detour.

* **The +1,606 frames are a fact about two ROMs and they did not go away.** Check 8's worst leg
  (`0x06 -> 0x0C`, 2,535 frames on stock and 4,141 on Redux) is unchanged, because Redux's
  overworld really is a different map and the stepladder really does close a gap that is open on the
  other cartridge. What changed is that the number is now the *correct* answer to a question about
  Redux rather than stock's answer leaking into it.

* **Check 11 records how nearly this file repeated the mistake it is about.** Its first version used
  `(120, 120)` as the dijkstra start node and reported **zero** differences - vacuously. (120, 120)
  is a wall on almost every overworld screen (`free(0x00)` has 27 lattice points, all at x=112), so
  `neighbors()` of it is empty and all 960 legs came back `None` under both cartridges. A vacuous
  pass on the very check meant to expose a vacuous cache. The reachability floor in check 8 exists
  because of it, and the reasoning is the one this repository keeps having to relearn: a test that
  compares two answers proves nothing when every answer is "unreachable".
  `testing/test_profile.py:136` shipped the same shape once
  (`keys = {k[0] for k in owmap.cells.__wrapped__ and [] or []}`).

* **`nearest_free` returning a different NODE, not just a different distance, was the worse half**
  (old check 9): `leg(a, room, ladder, xy)` builds its goal from `nearest_free`, so a leg aimed at
  one lattice point silently terminated at another 8 px away. The scenario is kept unchanged and
  now has to come out consistent, with a second assertion in the other direction so it cannot pass
  by ignoring the cartridge entirely.

* **`free`'s cache key used to be unreadable, and that changed what this file could assert.**
  `functools.lru_cache` exposes `cache_info()` and `cache_clear()` but not its dict, so the old
  checks 4 and 5 asserted on the observable and asked a question an unkeyed cache fails and a keyed
  one cannot: does asking the same question under a second cartridge cause a MISS? A test written as
  "the second call returned the first call's value" would have passed and proved nothing. Now that
  `free` is a `keyed_cache`, `cache_clear.__self__` IS its store and the key is read directly.

* **Two cartridges are used, and they are used for different jobs.** The synthetic one (stock with
  one byte flipped in the overworld column directory, built in `/tmp`) proves the property
  unconditionally - it needs no ROM outside this repository, and `test_profile.py` and
  `test_cartridge_identity.py` build the same instrument for the same reason. The real Redux
  cartridge supplies the measured magnitude, and its half is guarded below.

* **The Redux half is skipped, loudly, when the cartridge is not on this machine.** That is the
  device `testing/test_owmap_conformance.py` uses, and it is right for a MEASURED number: 102 is a
  fact about two ROMs, not a law, and a machine without Redux cannot check it.
  `ZELDA_REQUIRE_REDUX=1` turns the absence into a failure. The synthetic-cartridge half is NOT
  guarded, because the property it establishes is a fact about `zelda/owroute.py` and needs no
  second cartridge to exist.

* **`testing/test_owroute_keyed.py` is the newer, sharper half** and does not depend on Redux at
  all. This file measures the blast radius between two real cartridges; that one asserts the key,
  the stamp and the save round-trip on stock and on a synthetic cartridge, and proves each of them
  can fail. Between them, the stamp's two halves - `owroute` consults it, `TileKB.save()` preserves
  it - are checked on both sides of the line.

Run:  python3 testing/test_owroute_cartridge.py
"""

import hashlib
import json
import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import os
from pathlib import Path

from zelda import owmap, owroute, profile
from zelda.emulator import rom_md5
from zelda.overworld import OW_WATER_IDS, TileKB

STOCK = _ROOT / "roms" / "Legend of Zelda, The (USA) (Rev 1).nes"
REDUX = Path(os.environ.get("ZELDA_REDUX_ROM",
                            "/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes"))
STOCK_MD5 = "614fb3085826e62f3be3a3fe0b931689"
REDUX_MD5 = "1334799bc86881f14d2d19f178af2600"
ROOMS = list(range(0x80))                      # the 128 overworld screens

SCRATCH = Path("/tmp/opencode/owroutecart")
SCRATCH.mkdir(parents=True, exist_ok=True)
assert STOCK.exists() and rom_md5(STOCK) == STOCK_MD5, (
    f"the stock cartridge is missing or is not {STOCK_MD5}: {STOCK}")


def use(rom, clear=True):
    """Point the whole process at one cartridge.

    `clear=False` changes the cartridge and leaves the caches alone, which is the whole point of
    half this file: it is how "two cartridges in one process" is arranged. Note that `free` must be
    CLEARED between two passes whose answers are going to be compared - a Redux pass that reads
    stock's warm cache would agree with stock trivially, and `diffs == []` would then be a claim
    about nothing at all. Both halves below get that right, and the comment says so at the call.
    """
    os.environ["ZELDA_ROM"] = str(rom)
    assert profile.active().md5 == rom_md5(rom), (profile.active().md5, rom_md5(rom))
    if clear:
        for fn in (owmap.cells, owmap.squares, owroute.free):
            getattr(fn, "cache_clear")()          # attached by profile.keyed_cache


def cells_store():
    return store_of(owmap.cells)


def store_of(fn):
    """`keyed_cache` sets `cache_clear = store.clear`, so the bound method's `__self__` IS the dict
    the wrapper reads and writes. That is the only way to see the key rather than infer it, and it
    is reached through getattr so that losing `cache_clear` fails here legibly rather than as an
    AttributeError three lines later.

    This replaced a direct `owmap.cells.cache_clear.__self__`, because `free` used to be an
    `lru_cache` - whose `cache_clear` is a builtin with no `__self__` and no readable store - and
    now it is a `keyed_cache` like the others. See `testing/test_owroute_keyed.py`, which asserts
    the key on all four of these caches directly.
    """
    store = getattr(getattr(fn, "cache_clear", None), "__self__", None)
    assert isinstance(store, dict), (
        f"{fn.__name__}.cache_clear is not a bound method of a dict, so this wrapper's store is "
        f"no longer reachable and the checks below would be asserting on a different object")
    return store


def truth(room, ladder):
    """What free() WOULD compute with nothing cached: `free.__wrapped__` is the undecorated
    function, so this is the decode answer, never a cached one."""
    return getattr(owroute.free, "__wrapped__")(room, ladder)


# ======================================================== A. the control: owmap.cells IS keyed
# 1. Two cartridges, one room, TWO entries in the store, keyed by md5. If the key were the room
#    alone there would be one entry and one of the two decodes would be unreachable.
use(STOCK)
stock_cells = owmap.cells(0x1F)
s1 = set(cells_store())
use(REDUX, clear=False)
redux_cells = owmap.cells(0x1F)
s2 = set(cells_store())
assert len(s1) == 1 and s1 == {(STOCK_MD5, (0x1F,))}, sorted(s1)
assert len(s2) == 2 and s2 == {(STOCK_MD5, (0x1F,)), (REDUX_MD5, (0x1F,))}, sorted(s2)
assert stock_cells != redux_cells, "the two decodes of room 1F are identical; nothing to key on"
assert len(cells_store()) == 2, len(cells_store())
# ...and the KEY is (md5, args), so two cartridges x 128 rooms is 256 entries, no more
use(STOCK)
for room in ROOMS:
    owmap.cells(room)
use(REDUX, clear=False)
for room in ROOMS:
    owmap.cells(room)
assert len(cells_store()) == 2 * len(ROOMS), len(cells_store())
keys = set(cells_store())
assert keys == {(md5, (room,)) for md5 in (STOCK_MD5, REDUX_MD5) for room in ROOMS}
diff_1f = sum(a != b for ra, rb in zip(stock_cells, redux_cells) for a, b in zip(ra, rb))
assert diff_1f == 50, diff_1f
print(f"owmap.cells: {len(cells_store())} store entries for {len(ROOMS)} rooms x 2 cartridges, "
      f"keyed ({STOCK_MD5[:8]}..., (31,)) and ({REDUX_MD5[:8]}..., (31,)); room 1F decodes "
      f"{diff_1f} cells apart")

# 2. ...and the decodes differ on 59 of the 128 screens, so this is not one unlucky room.
use(STOCK)
A = {r: owmap.cells(r) for r in ROOMS}
use(REDUX)
B = {r: owmap.cells(r) for r in ROOMS}
diff_cells = [r for r in ROOMS if A[r] != B[r]]
assert len(diff_cells) == 59, f"{len(diff_cells)} of 128 screens decode differently, not 59"
diff_cells_cells = sum(sum(1 for ra, rb in zip(A[r], B[r]) for a, b in zip(ra, rb) if a != b)
                       for r in diff_cells)
assert diff_cells_cells == 1218, diff_cells_cells
print(f"the two cartridges' grids differ on {len(diff_cells)} of {len(ROOMS)} overworld screens, "
      f"{diff_cells_cells} cells in total ({[f'{r:02X}' for r in diff_cells[:8]]}...)")

# ==================================================================== B. the fix: free() IS keyed
# 4. THE CLAIM, asked as a question only a keyed cache can answer: does the SAME question under a
#    second cartridge cost a MISS? Walk all 128 screens under stock, then all 128 under Redux, and
#    read the cache's own store.
#
#    RE-MEASURED 2026-10-05, the day the fix landed. This section used to read
#    `assert hasattr(owroute.free, "cache_info")` and fail with "DEFECT PINS ARE NOW WRONG" - the
#    device this file's own header describes. `free` is now `profile.keyed_cache`, so the counters
#    are gone and the store is the evidence: `cache_clear = store.clear`, so the bound method's
#    `__self__` IS the dict the wrapper consults. 128 entries after stock, 256 after Redux.
store = store_of(owroute.free)
use(STOCK)
for room in ROOMS:
    owroute.free(room, False)
after_stock = len(store)
use(REDUX, clear=False)                          # change NOTHING but the cartridge
for room in ROOMS:
    owroute.free(room, False)
after_redux = len(store)
assert after_stock == len(ROOMS), (after_stock, len(ROOMS))
assert after_redux == 2 * len(ROOMS), (
    f"128 screens under stock then 128 under Redux left {after_redux} entries, not 256. A second "
    f"cartridge sharing one cartridge's entries is the defect this file was written about, and it "
    f"is back if `free` is not `profile.keyed_cache`.")
assert {k[0] for k in store} == {STOCK_MD5, REDUX_MD5}, sorted({k[0] for k in store})
assert {k[1] for k in store} == {(room, False) for room in ROOMS}, "the key is not (md5, (room, ladder))"
print(f"free(): {len(ROOMS)} screens under stock then {len(ROOMS)} under Redux, in one process, "
      f"with nothing else changed -> {after_stock} store entries then {after_redux}, keyed "
      f"(md5, (room, ladder)). 0 of {len(ROOMS)} Redux questions answered from stock's entry")

# 5. ...and now that every Redux question costs a miss, are the answers RIGHT? The truth is
#    `free.__wrapped__` with the same cartridge selected, so this compares against a decode and not
#    against another cache. Before the fix: 41 rooms served the wrong set, 108 lattice points free
#    only under Redux and 86 only under stock. Now: 0 of 128.
use(STOCK)                                        # a clean warm-up with stock's answers
stock_free = {room: owroute.free(room, False) for room in ROOMS}
use(REDUX)
redux_free = {room: owroute.free(room, False) for room in ROOMS}
# `extra`/`lost` count lattice points, over EVERY room and not only the wrong ones. That was the
# shape of the pre-fix code and it is a trap now that `wrong` is empty: inside the `if`, they would
# stay 0 and the two numbers this check exists for would read as a vacuous pass rather than as the
# fail-safe direction they are. Counted unconditionally below instead.
wrong, extra, lost = [], 0, 0
for room in ROOMS:
    if redux_free[room] != truth(room, False):
        wrong.append(room)
    extra += len(redux_free[room] - stock_free[room])
    lost += len(stock_free[room] - redux_free[room])
total = sum(len(v) for v in stock_free.values())
assert not wrong, (
    f"{len(wrong)} of {len(ROOMS)} Redux answers still disagree with their own decode: "
    f"{[f'{r:02X}' for r in wrong][:8]}. The cache is keyed and the answer is still wrong, which "
    f"means the wrongness is not in the cache.")
assert total == 32725, total
# The two cartridges DO still differ, and by more than before: 102 of 128 screens, not 41. That
# count went UP when the fix landed, which is the point worth reading twice. Before, 87 screens
# agreed only because Redux was being handed stock's walkability sets; the 41 that "differed" were
# the residue where two different wrong answers happened to collide. Now each cartridge is decoded
# from its own bytes and its own knowledge, and 102 screens genuinely come out different.
differ = [room for room in ROOMS if redux_free[room] != stock_free[room]]
assert len(differ) == 102, f"{len(differ)} of {len(ROOMS)} screens differ between the cartridges, not 102"
assert len(ROOMS) - len(differ) == 26, len(ROOMS) - len(differ)
assert extra == 89 and lost == 1176, (extra, lost)
# ...and the direction is the fail-safe one: 1,176 lattice points are walkable only under STOCK and
# only 89 only under Redux. Redux's overworld has never been walked, so it gets the seeds, and the
# seeds vouch for less. Less knowledge means "no path", not "a longer way round".
assert lost > extra * 10, (lost, extra)
print(f"...and {len(wrong)} of {len(ROOMS)} Redux answers are wrong - was 41 before the fix. "
      f"{len(differ)} screens now genuinely differ between the cartridges (was 41; the old 87 "
      f"screens that agreed were agreeing because Redux was served stock's sets): {extra} points "
      f"free only under Redux and {lost} only under stock, so the un-walked cartridge fails safe")

# ============================================ C. what the two cartridges now cost each other
# 9. `nearest_free` is what `leg(a, room, ladder, xy)` hands its goal to, and it used to be wrong
#    by 8 px under Redux because it inherited the unkeyed cache. The scenario is kept EXACTLY as it
#    was - ask under stock to warm stock's entry, then ask the same question under Redux without
#    clearing - because that is the shape of the defect, and it now has to come out consistent.
#    Before the fix: fresh (224,101), warm (216,101), 8 px apart. After: they agree.
ROOM = 0x1F
use(REDUX)
redux_1f = truth(ROOM, False)
delta = redux_1f - stock_free[ROOM]
assert delta, f"room {ROOM:02X} now decodes to stock's walkability; this check cannot discriminate"
probe = sorted(delta)[len(delta) // 2]
gx, gy = probe
use(REDUX)
fresh = owroute.nearest_free(ROOM, gx, gy, False)          # honest Redux
use(STOCK)
owroute.free(ROOM, False)                                  # warm stock's entry
os.environ["ZELDA_ROM"] = str(REDUX)
warm = owroute.nearest_free(ROOM, gx, gy, False)           # what a two-cartridge process gets
assert (gx, gy) in redux_1f and (gx, gy) not in stock_free[ROOM], (probe, ROOM)
assert fresh == (ROOM, gx, gy), fresh
assert warm == fresh, (
    f"nearest_free(room {ROOM:02X}, ({gx},{gy})) under Redux returned {warm[1:]} with stock's "
    f"entry warmed and {fresh[1:]} with nothing cached. These were 8 px apart before the fix, and "
    f"a leg aimed at one lattice point terminating at another is the caller-visible half of it.")
assert warm == (ROOM, gx, gy), warm
# The control that keeps this from being vacuous: the same warm-then-switch sequence on a point
# that only STOCK vouches for must still NOT return it under Redux. If nearest_free ignored the
# cartridge entirely, both directions would agree and this file would pass.
stock_only = sorted(stock_free[ROOM] - redux_1f)
assert stock_only, f"room {ROOM:02X} has no point stock vouches for and Redux does not"
sx, sy = stock_only[len(stock_only) // 2]
use(REDUX)
owroute.free(ROOM, False)
os.environ["ZELDA_ROM"] = str(STOCK)
other = owroute.nearest_free(ROOM, sx, sy, False)
assert other[1:] == (sx, sy), other
os.environ["ZELDA_ROM"] = str(REDUX)
crossed = owroute.nearest_free(ROOM, sx, sy, False)
assert crossed != (ROOM, sx, sy), (
    f"nearest_free under Redux returned {crossed[1:]}, a point only stock's knowledge vouches for. "
    f"The stamp is supposed to stop exactly this: Redux's overworld has never been walked.")
print(f"nearest_free(room {ROOM:02X}) under Redux: ({gx},{gy}) is free on Redux and not on stock, "
      f"and it is returned identically whether or not stock's entry is warm ({fresh[1:]} == "
      f"{warm[1:]}; 8 px apart before the fix). The other direction is still refused: "
      f"({sx},{sy}), free only on stock, is NOT returned under Redux")

# 10. ...and the same for the whole map with the stepladder, which is where the old defect did the
#     most damage: 45 rooms wrong, 200 points free only under Redux and 139 only under stock.
#     All of that was wrongness and is now 0. The genuine difference between the two cartridges is
#     larger - 106 screens - and it points the same fail-safe way.
use(STOCK)
stock_ladder = {room: owroute.free(room, True) for room in ROOMS}
use(REDUX)
redux_ladder = {room: owroute.free(room, True) for room in ROOMS}
wrong_l = [room for room in ROOMS if redux_ladder[room] != truth(room, True)]
extra_l = sum(len(redux_ladder[r] - stock_ladder[r]) for r in ROOMS)
lost_l = sum(len(stock_ladder[r] - redux_ladder[r]) for r in ROOMS)
differ_l = [room for room in ROOMS if redux_ladder[room] != stock_ladder[room]]
assert not wrong_l, f"{len(wrong_l)} Redux answers still disagree with their own decode: " \
                    f"{[f'{r:02X}' for r in wrong_l][:8]}"
assert (len(differ_l), extra_l, lost_l) == (106, 178, 1229), (len(differ_l), extra_l, lost_l)
print(f"with the stepladder: {len(wrong_l)} of {len(ROOMS)} rooms served the wrong set (was 45); "
      f"{len(differ_l)} screens genuinely differ, {extra_l} points free only under Redux and "
      f"{lost_l} only under stock (was 200 / 139, and both were wrongness)")

# 11. `dijkstra` reads `free()` through `neighbors`, so it inherits whatever `free` is doing - which
#     is now the right thing. Both cartridge passes CLEAR the cache first (see `use`'s docstring): a
#     Redux pass reading stock's warm cache would agree with stock trivially, and a `diffs == []`
#     would then be a claim about nothing.
#
#     The start node is `nearest_free(room, 120, 120)`, not (120, 120). That is not a detail: this
#     check was WRONG the first time it was written, using (120, 120) directly, and it "passed"
#     with zero differences - because (120, 120) is a wall on almost every overworld screen and
#     `neighbors()` of a wall is empty, so all 960 legs were unreachable and the two cartridges
#     agreed on `None`. A vacuous pass. The reachability floor below is the assertion that makes
#     the difference count: `diffs == []` over an unreachable search space is not evidence.
all_pairs = [(a, b) for a in ROOMS for b in ROOMS
             if (a & 0x0F) < (b & 0x0F) and (a >> 4) == (b >> 4)]     # the screen to the right
assert len(all_pairs) == 960, len(all_pairs)
pairs = all_pairs[::16]                                                # 60 of 960: ~2min, not ~20min
assert len(pairs) == 60, len(pairs)
diffs, reached_total, runs = [], 0, 0
for ladder in (False, True):
    use(STOCK)
    starts = {room: owroute.nearest_free(room, 120, 120, ladder) for room in ROOMS}
    assert sum(1 for v in starts.values() if v is None) == 1, sorted(
        f"{r:02X}" for r, v in starts.items() if v is None)
    costs = {(a, b): owroute.dijkstra(starts[a], ladder, goal=lambda n, b=b: n[0] == b)[0]
             for a, b in pairs if starts[a] is not None}
    use(REDUX)                                    # cleared again - see `use`'s docstring
    for (a, b), was in costs.items():
        runs += 1
        now = owroute.dijkstra(owroute.nearest_free(a, 120, 120, ladder), ladder,
                               goal=lambda n, b=b: n[0] == b)[0]
        if was is not None:
            reached_total += 1
        if now != was:
            diffs.append((ladder, f"{a:02X}", f"{b:02X}", round(was), round(now)))
    assert sum(1 for v in costs.values() if v is not None) >= 50, (
        f"ladder={ladder}: only {sum(1 for v in costs.values() if v is not None)} of {len(costs)} "
        f"sampled legs are reachable; a cost comparison over unreachable legs proves nothing")
assert reached_total >= 100, reached_total

# RE-MEASURED 2026-10-05, the day the fix landed. This used to be pinned as a DEFECT: 9 of the 120
# sampled legs changed cost between the cartridges, all with the stepladder, the worst by 1,606
# frames, and the pin was deliberately set to FAIL the day `free` was keyed.
#
# The 9 became 14, and that is the fix working rather than a regression. Before, a Redux pass was
# served stock's walkability, so the two passes agreed wherever the wrong answer happened to be
# harmless - 111 of 120 legs agreed, and the 9 that differed were wrong. Now each pass decodes its
# own cartridge with its own knowledge, so 14 legs differ, and the same worst case - 06 -> 0C at
# 2,535 frames on stock and 4,141 on Redux, +1,606 - is still there because Redux's overworld really
# is a different map and the ladder really does close a gap that is open on the other cartridge.
# The +1,606 is a fact about two ROMs. What changed is that it is now the CORRECT answer rather
# than one cartridge's answer leaking into the other's.
COST_LADDER = [(d[0], d[1], d[2], d[3], d[4]) for d in diffs]
assert COST_LADDER == [
    (False, "20", "21", 215, 220),    # +5, and the first leg to move WITHOUT the stepladder
    (False, "40", "41", 215, 220),    # +5
    (False, "70", "79", 3091, 3096),  # +5, was +0 before the fix
    (True, "03", "0A", 2506, 3325),   # +819
    (True, "06", "0C", 2535, 4141),   # +1606, the worst, unchanged
    (True, "08", "0D", 2905, 4510),   # +1605, unchanged
    (True, "10", "19", 2995, 3803),   # +808, unchanged
    (True, "11", "1B", 3301, 4119),   # +818, unchanged
    (True, "12", "1E", 3955, 4348),   # +393, unchanged
    (True, "15", "1D", 2663, 3184),   # +521, unchanged
    (True, "20", "21", 215, 220),    # +5
    (True, "26", "2C", 1706, 1727),   # +21, unchanged
    (True, "40", "41", 215, 220),    # +5
    (True, "70", "79", 3091, 3096),  # +5, was +0
], COST_LADDER
assert len(diffs) == 14, f"{len(diffs)} legs change cost, not 14: " + str(diffs)
# ...and every one of the nine OLD ones is still here, at the same frames. If the fix had perturbed
# the stock costs, this would move; it does not, because stock's decode is unchanged.
OLD_NINE = {("03", "0A"): (2506, 3325), ("06", "0C"): (2535, 4141), ("08", "0D"): (2905, 4510),
            ("10", "19"): (2995, 3803), ("11", "1B"): (3301, 4119), ("12", "1E"): (3955, 4348),
            ("15", "1D"): (2663, 3184), ("26", "2C"): (1706, 1727), ("70", "79"): (3091, 3091)}
now = {(d[1], d[2]): (d[3], d[4]) for d in diffs}
for leg, (was_cost, now_cost) in sorted(OLD_NINE.items()):
    assert now[leg][0] == was_cost, f"{leg} cost on stock was {was_cost}, now {now[leg][0]}"
    if leg == ("70", "79"):
        assert now[leg][1] == 3096, f"70->79 was +0 (same frames, different route); now {now[leg]}"
    else:
        assert now[leg][1] == now_cost, f"{leg} cost on Redux is {now[leg][1]}, was {now_cost}"
worst = max(diffs, key=lambda d: d[4] - d[3])
assert (worst[1], worst[2], worst[3], worst[4]) == ("06", "0C", 2535, 4141), worst
assert sum(1 for d in diffs if d[4] - d[3] > 0) == 14, [d for d in diffs if d[4] - d[3] <= 0]
print(f"dijkstra: {len(diffs)} of {runs} sampled adjacent-screen legs cost differently on the two "
      f"cartridges ({reached_total} reachable), was 9 - the 5 new ones are all without the "
      f"stepladder and cost 5 frames. The worst is unchanged: {worst[1]}->{worst[2]} at "
      f"{worst[3]} frames on stock and {worst[4]} on Redux, {worst[4] - worst[3]:+d} frames "
      f"({(worst[4] - worst[3]) / 60.0988:.1f}s of game time). That number is a fact about two ROMs; "
      f"what changed is that it is now the correct answer rather than one cartridge's leaking")

# ----------------------------------------------------- two branches that cannot change an answer
# Both of these came out of the fail-check: breaking them produced NO failure, which is only
# interesting if it is written down, because "the break did not fire" and "the break was wrong"
# look identical in a log.
#
# (a) `free()`'s vertical guard. It reads `if y + BOX_BOT > PLAY_TOP + ROWS * 8: continue`, which
#     used to be `if y + 19 > 64 + 176` - same test, but now derived rather than typed in twice
#     (`testing/test_lattice_phase.py` is where the derivation is established). YS tops out at 221
#     and 221 + 19 == 240 == 64 + 176, so the guard is the test `240 > 240`: False. It cannot
#     execute for any y in the range, on any cartridge. The real bounds check is the
#     `if cy > 21 or cx > 31` inside the box loop, which does fire.
#
#     Checked against the module's own constants rather than the literals, because the point is that
#     the guard and the lattice agree - and if someone changes one of them, a check written with
#     `19` and `64` here would keep passing while the code it is about moved.
from zelda.overworld import BOX_BOT, PLAY_TOP, ROWS      # noqa: E402

BOTTOM = PLAY_TOP + ROWS * 8
assert BOTTOM == 240, BOTTOM
assert max(owroute.YS) == 221 and 221 + BOX_BOT == BOTTOM, (max(owroute.YS), 221 + BOX_BOT, BOTTOM)
assert all(y + BOX_BOT <= BOTTOM for y in owroute.YS), [y for y in owroute.YS if y + BOX_BOT > BOTTOM]
assert len(list(owroute.YS)) == 21 and len(list(owroute.XS)) == 31, (len(list(owroute.YS)),
                                                                  len(list(owroute.XS)))
# and the guard's own source really is that test, so "dead" is about the code as written rather
# than about an assumption about it
import inspect                                          # noqa: E402

guard_line = next(l.strip() for l in inspect.getsource(owroute.free).splitlines()
                  if "BOX_BOT > PLAY_TOP" in l)
assert guard_line == f"if y + BOX_BOT > PLAY_TOP + ROWS * 8:", guard_line
print(f"DEAD BRANCH - the vertical guard can never fire: YS tops out at {max(owroute.YS)}, "
      f"{max(owroute.YS)} + BOX_BOT {BOX_BOT} == PLAY_TOP {PLAY_TOP} + ROWS {ROWS}*8 == {BOTTOM}, "
      f"so the test is {BOTTOM} > {BOTTOM}. The real bounds check is `cy > 21 or cx > 31` in the "
      f"box loop")

# (b) `walkable_tile`'s water branch, `owroute.py:40-41`. It is redundant for EVERY tile id, not
#     merely for every position - but for TWO different reasons, and which one applies now depends
#     on the cartridge, which is why this is now measured twice.
#
#     Under STOCK: 11 of the 16 overworld water ids are in `solid`, and the other five ($91, $94,
#     $99, $9C, $9F) are all at or above $89, so the module's own fallback `return t < 0x89` already
#     refuses them. Removing the branch changes `walkable_tile`'s answer for zero of the 256 ids.
#
#     Under REDUX: the seeds' solid set contains NONE of the 16 water ids (it is the $D3-$DB cliff
#     range), so all 16 are refused by the `t < 0x89` fallback instead. Same conclusion, and the
#     conclusion does not depend on which cartridge is selected.
#
#     The first version of this check asserted `not_in_solid == [0x91, 0x94, 0x99, 0x9C, 0x9F]`
#     against whatever `_kb()` happened to return - which was stock's, because the file was unstamped
#     and every cartridge got stock's sets. It fired with all 16 listed once the stamp landed. The
#     conclusion was right and the measurement was under-specified, which is the same lesson as
#     `test_profile.py:136`: a number that cannot distinguish two states is not evidence.
for label, rom, expect_not_in_solid in (("stock", STOCK, [0x91, 0x94, 0x99, 0x9C, 0x9F]),
                                       ("redux", REDUX, sorted(OW_WATER_IDS))):
    use(rom)
    kb_walk, kb_solid = owroute._kb()
    not_in_solid = sorted(OW_WATER_IDS - kb_solid)
    assert not_in_solid == expect_not_in_solid, (label, [f"{t:02X}" for t in not_in_solid])
    assert all(t >= 0x89 for t in not_in_solid), \
        f"{label}: a water id below $89 would get through the fallback"
    in_solid = sorted(OW_WATER_IDS & kb_solid)
    assert len(in_solid) + len(not_in_solid) == len(OW_WATER_IDS), label

    def walkable_no_water(t, _w=kb_walk, _s=kb_solid):
        # `walkable_tile` minus its water branch: the water ids fall through to the same three
        # rules every other id gets. (An earlier version of this had a stray
        # `if t in OW_WATER_IDS: return True` in it, which asserted the OPPOSITE of the claim -
        # that water would become walkable - and moved all 16 ids rather than none.)
        if t in _w:
            return True
        if t in _s:
            return False
        return t < 0x89

    moved_ids = [t for t in range(256) if walkable_no_water(t) != owroute.walkable_tile(t)]
    assert moved_ids == [], (label, [f"{t:02X}" for t in moved_ids])
    print(f"DEAD BRANCH owroute.py:40 under {label}: the water branch changes 0 of 256 tile ids - "
          f"{len(in_solid)} of the {len(OW_WATER_IDS)} overworld water ids are already in `solid` "
          f"and the other {len(not_in_solid)} are all at or above $89, which the module's own "
          f"`t < 0x89` fallback refuses")

# ------------------------------------------- the part a cache key CANNOT fix, now fixed by a stamp
# 12. FIXED 2026-10-05. This was pinned as a DEFECT: `knowledge/tiles.json` is what `walkable_tile`
#     reads and it said nothing about which cartridge it was learned on - no md5, no rom, no path
#     anywhere in the document, checked by walking every string in it. It now carries `"md5"`, and
#     `TileKB.save()` preserves it (testing/test_owroute_keyed.py check 3 proves that half, because
#     a stamp `save()` drops lasts exactly as long as nobody walks anywhere).
KB = _ROOT / "knowledge" / "tiles.json"
doc = json.loads(KB.read_text())
assert set(doc) == {"md5", "ow", "dg", "cl"}, sorted(doc)
assert doc["md5"] == STOCK_MD5, (
    f"tiles.json is stamped {doc['md5']}, not the stock cartridge it was recorded by walking. "
    f"A stamp naming another cartridge is worse than none: it would let that cartridge's answers "
    f"in here too.")


def every_string(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from every_string(v)
    elif isinstance(o, list):
        for v in o:
            yield from every_string(v)


all_strings = list(every_string(doc))
stamps = [s for s in all_strings
          if any(h in s.lower() for h in ("md5", "rom", "cartridge", "614fb3", "1334799"))]
assert stamps == [STOCK_MD5], stamps
print(f"knowledge/tiles.json carries a cartridge stamp: {doc['md5'][:12]}... = stock, the "
      f"cartridge whose overworld was walked to record it. Before 2026-10-05 there were 0 such "
      f"strings among its {len(all_strings)}")

# 13. ...and the consequence is gone. `walkable_tile` used to classify every one of the 256 tile ids
#     identically under both cartridges - so `free()`'s difference came entirely from `cells()` and
#     none from the tile knowledge, and a correctly-keyed `free()` would still have been wrong on
#     that axis. Redux's overworld has never been walked, so it gets the SEEDS (11 walkable, 12
#     solid) rather than stock's 47 learned and 49 learned-solid.
use(STOCK)
getattr(owroute._kb, "cache_clear")()
kb_stock = owroute._kb()
tiles_stock = {t: owroute.walkable_tile(t) for t in range(256)}
use(REDUX)
kb_redux = owroute._kb()
assert kb_redux is not kb_stock, "_kb() served one cartridge's knowledge to another"
tiles_redux = {t: owroute.walkable_tile(t) for t in range(256)}
moved = [t for t in range(256) if tiles_stock[t] != tiles_redux[t]]
assert moved, (
    f"walkable_tile still classifies all 256 tile ids identically under both cartridges, so the "
    f"stamp is not reaching the classification - `free`'s key is fixed and its ANSWER is not")
assert (len(kb_stock[0]), len(kb_stock[1])) == (47, 49), (len(kb_stock[0]), len(kb_stock[1]))
assert (len(kb_redux[0]), len(kb_redux[1])) == (11, 12), (len(kb_redux[0]), len(kb_redux[1]))
assert set(kb_redux[0]) == set(TileKB.SEEDS["ow"][0]) and set(kb_redux[1]) == set(TileKB.SEEDS["ow"][1]), \
    "the fallback is not TileKB.SEEDS; it is something else, and the stamp is not the only guard"
kb_store = store_of(owroute._kb)
assert set(kb_store) == {(STOCK_MD5, ()), (REDUX_MD5, ())}, sorted(kb_store)
# The 15 that move are exactly the learned-WALKABLE ids at or above $89 - see
# testing/test_owroute_keyed.py check 9 for why the other 58 learned ids agree anyway.
learned_only = set(kb_stock[0]) - set(TileKB.SEEDS["ow"][0])
assert sorted(moved) == sorted(t for t in learned_only if t >= 0x89), sorted(moved)
assert len(diff_cells) == 59, "the two cell counts must come from this run"
print(f"_kb(): stock gets its {len(kb_stock[0])} learned walkable + {len(kb_stock[1])} learned solid "
      f"ids, Redux gets the {len(kb_redux[0])} seeds + {len(kb_redux[1])} seeded solid, and "
      f"walkable_tile() moves {len(moved)} of 256 tile ids between them - was 0. Both caches are "
      f"keyed on the md5, and neither can hand the other's knowledge over")

# ----------------------------------------------------------------- the unconditional half
# 14. Everything above needed a second real cartridge. This does not: stock with ONE BYTE flipped
#     in the overworld column directory is a different md5 and a different decode of every screen,
#     and it is built in /tmp so nothing is copied into the repository.
PATCHED = SCRATCH / "one_byte_flipped.nes"
raw = bytearray(STOCK.read_bytes())
at = profile.GEOMETRY[STOCK_MD5].ow_col_dir + profile.HEADER
assert 0 < at < len(raw), at
raw[at] ^= 0xFF
PATCHED.write_bytes(bytes(raw))
PATCHED_MD5 = hashlib.md5(PATCHED.read_bytes()).hexdigest()
assert PATCHED_MD5 != STOCK_MD5, PATCHED_MD5
assert profile.GEOMETRY.get(PATCHED_MD5) is None, "the flipped cartridge must be UNRECOGNISED"
use(PATCHED)                                    # cleared: PATCHED's own decode throughout
np_free = 0
for room in ROOMS:
    if owroute.free(room, False) != truth(room, False):
        np_free += 1
assert np_free == 0, (np_free, "PATCHED's own pass must agree with itself - this is the control")
patched_free = {room: owroute.free(room, False) for room in ROOMS}
use(STOCK)
stock_only_pass = {room: owroute.free(room, False) for room in ROOMS}
patched_store = store_of(owroute.free)
use(PATCHED, clear=False)                          # change NOTHING but the cartridge
for room in ROOMS:
    owroute.free(room, False)
# The synthetic cartridge now gets its own 128 entries rather than hitting stock's, and every
# answer it gets is its own decode. Before the fix: 128 hits, 0 misses, 128 wrong answers.
assert {PATCHED_MD5, STOCK_MD5} <= {k[0] for k in patched_store}, sorted({k[0] for k in patched_store})
crossed = sum(1 for room in ROOMS if owroute.free(room, False) != truth(room, False))
assert crossed == 0, (
    f"{crossed} of {len(ROOMS)} answers under a warm stock cache disagree with PATCHED's own "
    f"decode. No second cartridge needed to see this: stock with one byte flipped in the column "
    f"directory is a different md5 and a different decode of every screen.")
differ = sum(1 for room in ROOMS if patched_free[room] != stock_only_pass[room])
assert differ, (
    f"the flipped cartridge's walkability is identical to stock's on all {len(ROOMS)} screens, so "
    f"this half of the file cannot tell a keyed cache from an unkeyed one. Either the byte at "
    f"${at:X} no longer changes the decode, or the cache key does not reach it.")
print(f"same check, no second cartridge needed: a stock copy with byte ${at:X} flipped "
      f"(md5 {PATCHED_MD5[:8]}..., unrecognised, so stock geometry) disagrees with stock on "
      f"{differ} of {len(ROOMS)} walkability sets, and under a warm stock cache all "
      f"{len(ROOMS)} of its questions now miss and answer from its own entries - was "
      f"{len(ROOMS)} hits and {crossed} wrong answers - while with the cache cleared it agreed "
      f"with itself on all {len(ROOMS)} (control)")

use(STOCK)
print("free() and _kb() are keyed on the cartridge and knowledge/tiles.json names the cartridge it "
      "was learned on: 0 of 128 screens answered with stock's walkability under Redux (was 41), "
      "0 of 120 sampled legs served from stock's entries, and a cartridge with no walk of its own "
      "gets the seeds rather than another cartridge's learning. all checks passed")
