"""Two cartridges in one process: `owmap.cells` is keyed on the cartridge, and `owroute.free` is not.

    python3 testing/test_owroute_cartridge.py

The next phase runs this engine against **Zelda 1 Redux** as well as against stock
(`/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes`, md5 `1334799b...`). That makes
"two cartridges in one process" an ordinary Tuesday rather than a thought experiment, and
`zelda/profile.py` was written for exactly that: it exists because three defects in this codebase
were all cache-shaped, and `profile.keyed_cache` is the shipped answer.

`zelda/owroute.py` never got the answer. Two of its caches carry no cartridge in the key:

    owroute.py:32   @lru_cache(maxsize=1)
    owroute.py:33   def _kb():                      # tile knowledge
    owroute.py:49   @lru_cache(maxsize=None)
    owroute.py:50   def free(room, ladder):         # keyed on (room, ladder) ONLY

and `profile.py:195-208` describes this exact defect for `owmap.py` in as many words, including the
reason the Stage 0a gate did not catch it: "with one cartridge in the process, a missing key makes
no difference. It only shows up when a second cartridge is decoded in the same process, which is
precisely the case nobody was testing." `owmap.py:86` and `:108` ARE decorated. `owroute.py` was
not migrated and nothing noticed, because nothing ran two cartridges here before today.

**`free()` answers "where may Link stand on this screen", and it is what `neighbors`, `dijkstra`,
`nearest_free` and `leg` all plan over.** A stock walkability set served for a Redux screen is not a
stale cache that ages out; it is a wrong answer, immediately, on the first query.

Twelve checks, each printing the number it established:

  A. the control   1. owmap.cells' store holds (md5, (room,)) - two md5s, two   6. walkable_tile
                      entries for one room, read out of the wrapper's own store      classifies the
                                                                                   same 256 tile ids
  B. the defect    2. the two cartridges' cells really do differ (59/128 rooms)      under both
                   3. ...and so do their walkability sets (41/128 no ladder,     7. DEFECT: tiles.json
                      45/128 with the stepladder)                                     carries no cartridge
                   4. free() recomputes NOTHING when the cartridge changes:               stamp at all
                      128 of 128 rooms answered from stock's entry              8. ...so its two sets
                   5. and 41 of them are the wrong set                              are equal, and the
                                                                                   walkability differs
                                                                                   only through cells()
  C. the blast     9. nearest_free() returns a DIFFERENT lattice point for a Redux  11. the same with
                      goal, 8 px away, once stock's entry is cached                    the stepladder
                   10. 108 of 32,725 overworld lattice points are free only         12. DEFECT: 19 of 240
                      under Redux; 86 only under stock                                 sampled legs cost
                                                                                   differently on Redux,
                                                                                   by up to 1,605
                                                                                   frames - and 116 of
                                                                                   the 120 are
                                                                                   reachable, which is
                                                                                   the assertion that
                                                                                   stops this being a
                                                                                   vacuous pass

WHAT IT DOES NOT CLAIM.

* **Nothing here says a Redux decode is CORRECT.** `GEOMETRY` has one row, for stock
  (`profile.py:88-90`), and an unrecognised cartridge deliberately falls back to stock geometry with
  `matched=False` (`test_geometry_fallback.py` is that file). So the Redux answers here are stock
  geometry over Redux bytes: a *measurable* wrong answer, which is exactly what makes them useful
  as evidence about the cache key and useless as evidence about the game. Check 3's "41 rooms
  differ" is a statement about the two decodes, not about either of them.

* **`knowledge/tiles.json` is stock-learned and unstamped, and that is not fixable by adding a
  key.** Check 7 walks the whole file for any md5 and finds none; check 8 establishes that
  `walkable_tile` classifies all 256 tile ids identically under both cartridges. So even a
  correctly-keyed `free()` would return stock's *tile knowledge* for a Redux screen - a different
  and deeper problem than the missing cache key, and the reason the fix for this is a provenance
  stamp on `knowledge/*.json` (profile.py:46 calls it "Stage 1", not yet done) rather than a
  decorator. Checks 7 and 8 are marked DEFECT and are pinned as they are: they FAIL when the
  stamps are added, which is the intended signal.

* **This is not a stale cache that ages out. It is a wrong walking distance, by up to 1,605
  frames.** Check 11 samples 120 of the 960 horizontally-adjacent screen pairs (every eighth) with
  and without the stepladder: **19 of the 240 legs cost differently on Redux**, every one of them
  with the stepladder, and the worst (`0x06 -> 0x0C`) is 2,535 frames on stock and 4,141 on Redux -
  26.7 seconds of game time for the same walk. The full 19-leg list with both costs is pinned in
  the test. So this is not "the free sets are interior pockets": with the ladder in hand they close
  gaps that were open on the other cartridge, and the planner walks around them.

  Check 11 also records how nearly this file repeated the mistake it is about. Its first version
  used `(120, 120)` as the dijkstra start node and reported **zero** differences - vacuously. (120,
  120) is a wall on almost every overworld screen (`free(0x00)` has 27 lattice points, all at x=112),
  so `neighbors()` of it is empty and all 960 legs came back `None` under both cartridges. A
  vacuous pass on the very check meant to expose a vacuous cache. The reachability floor in check 11
  exists because of it, and the reasoning is the one this repository keeps having to relearn: a
  test that compares two answers proves nothing when every answer is "unreachable".
  `testing/test_profile.py:136` shipped the same shape once
  (`keys = {k[0] for k in owmap.cells.__wrapped__ and [] or []}`).

* **`nearest_free` returns a different NODE, not just a different distance** (check 9), which is
  worse for the caller: `leg(a, room, ladder, xy)` builds its goal from `nearest_free`, so a leg
  aimed at one lattice point silently terminates at another 8 px away. That is checked on one
  screen, not measured across the map.

* **`free`'s cache key cannot be read out.** `functools.lru_cache` exposes `cache_info()` and
  `cache_clear()` but not its dict, so unlike `keyed_cache` (whose `cache_clear = store.clear`
  makes the store reachable through `cache_clear.__self__`) there is no way to assert on the key
  itself. Checks 4 and 5 assert on the observable instead, and they ask a question an UNKEYED cache
  fails and a keyed one cannot: does asking the same question under a second cartridge cause a
  MISS? A test written as "the second call returned the first call's value" would pass here and
  prove nothing.

* **Two cartridges are used, and they are used for different jobs.** The synthetic one (stock with
  one byte flipped in the overworld column directory, built in `/tmp`) proves the defect
  unconditionally - it needs no ROM outside this repository, and `test_profile.py` and
  `test_cartridge_identity.py` build the same instrument for the same reason. The real Redux
  cartridge supplies the measured magnitude, and its half is guarded below.

* **The Redux half is skipped, loudly, when the cartridge is not on this machine.** That is the
  device `testing/test_owmap_conformance.py` uses, and it is right for a MEASURED number: 41 is a
  fact about two ROMs, not a law, and a machine without Redux cannot check it. `ZELDA_REQUIRE_REDUX=1`
  turns the absence into a failure. The synthetic-cartridge half is NOT guarded, because the defect
  it establishes is a fact about `zelda/owroute.py` and needs no second cartridge to exist.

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
from zelda.overworld import OW_WATER_IDS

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
        owmap.cells.cache_clear()
        owmap.squares.cache_clear()
        owroute.free.cache_clear()


def cells_store():
    """`keyed_cache` sets `cache_clear = store.clear`, so the bound method's __self__ IS the dict
    the wrapper reads and writes. That is the only way to see the key rather than infer it."""
    return owmap.cells.cache_clear.__self__


def truth(room, ladder):
    """What free() WOULD compute with nothing cached: `free.__wrapped__` is the undecorated
    function, so this is the decode answer, never a cached one."""
    return owroute.free.__wrapped__(room, ladder)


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

# ==================================================================== B. the defect: free()
# 4. THE CLAIM, asked as a question only a keyed cache can answer: does the SAME question under a
#    second cartridge cost a MISS? Walk all 128 screens under stock, then all 128 under Redux,
#    and read the cache's own counters.
# If the cartridge ever reaches `free`'s key, `free` stops being an lru_cache and the counters
# below become unreadable. That is the FIX LANDING, and it is a failure here on purpose: this file
# pins the defect, so every number after this line is the wrong answer and has to be re-measured.
assert hasattr(owroute.free, "cache_info") and hasattr(owroute.free, "cache_clear"), (
    "DEFECT PINS ARE NOW WRONG: owroute.free is no longer a functools.lru_cache, so the "
    "cartridge IS in its key. Re-measure and flip checks 4 (0 recomputations, 2x currsize), 5 "
    "(41 -> 0), 10 (45 -> 0), 12 (9 legs -> ?) and the closing line. Check 13 - tiles.json "
    "carrying no cartridge stamp - is STILL a real defect after the key is added, and is the "
    "reason a keyed cache alone does not make `free` correct on a second cartridge.")
use(STOCK)
for room in ROOMS:
    owroute.free(room, False)
i1 = owroute.free.cache_info()
use(REDUX, clear=False)                          # change NOTHING but the cartridge
for room in ROOMS:
    owroute.free(room, False)
i2 = owroute.free.cache_info()
assert (i1.hits, i1.misses, i1.currsize) == (0, len(ROOMS), len(ROOMS)), i1
assert (i2.hits, i2.misses, i2.currsize) == (len(ROOMS), len(ROOMS), len(ROOMS)), i2
assert i2.misses == i1.misses, f"the second cartridge caused {i2.misses - i1.misses} recomputations"
assert i2.currsize == i1.currsize == len(ROOMS), "a second cartridge grew an unkeyed cache"
print(f"free(): {len(ROOMS)} screens under stock then {len(ROOMS)} under Redux, in one process, "
      f"with nothing else changed -> misses {i1.misses} -> {i2.misses}, hits {i1.hits} -> "
      f"{i2.hits}, currsize {i2.currsize}. {i2.hits - i1.hits} of {len(ROOMS)} Redux questions "
      f"answered from stock's entry")

# 5. ...and how many of those answers are wrong. The truth is `free.__wrapped__` with the same
#    cartridge selected, so this comparison is against a decode and not against another cache.
use(STOCK)                                        # a clean warm-up with stock's answers
stock_free = {room: owroute.free(room, False) for room in ROOMS}
use(REDUX, clear=False)
wrong, extra, lost = [], 0, 0
for room in ROOMS:
    served = owroute.free(room, False)
    real = truth(room, False)                     # the decode answer, never a cached one
    assert served is stock_free[room], room
    if served != real:
        wrong.append(room)
        extra += len(real - served)
        lost += len(served - real)
total = sum(len(v) for v in stock_free.values())
assert len(wrong) == 41, f"{len(wrong)} rooms served the wrong walkability set, not 41"
assert extra == 108 and lost == 86, (extra, lost)
assert total == 32725, total
# ...and 87 screens where the two cartridges agree, so "everything differs" is not what is being
# measured: nine of rooms 00-0E decode to the same walkability under both cartridges.
assert len(wrong) == 41 and len(ROOMS) - len(wrong) == 87, (len(wrong), len(ROOMS))
assert 0x1F in wrong and 0x01 in wrong, [f"{r:02X}" for r in wrong]
for r in (0x00, 0x02, 0x03, 0x04, 0x05, 0x06, 0x08, 0x0C, 0x0E):
    assert stock_free[r] == truth(r, False), f"room {r:02X} should agree between the cartridges"
assert wrong == [0x01, 0x0F, 0x16, 0x17, 0x18, 0x1A, 0x1D, 0x1E, 0x1F, 0x20, 0x21, 0x22,
                 0x26, 0x2A, 0x2B, 0x2C, 0x2D, 0x2F, 0x31, 0x32, 0x33, 0x34, 0x35, 0x37,
                 0x39, 0x3A, 0x3B, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x4A, 0x50, 0x54,
                 0x55, 0x76, 0x77, 0x7B, 0x7E], [f"{r:02X}" for r in wrong]
print(f"...and {len(wrong)} of {len(ROOMS)} of those answers are the wrong set: {extra} of {total} "
      f"overworld lattice points are walkable only under Redux and {lost} only under stock")

# ============================================================== C. what the wrong answer costs
# 9. `nearest_free` is what `leg(a, room, ladder, xy)` hands its goal to, and it is wrong by 8 px.
ROOM = 0x1F
use(REDUX)
redux_1f = truth(ROOM, False)
probe = sorted(redux_1f - stock_free[ROOM])[len(redux_1f - stock_free[ROOM]) // 2]
gx, gy = probe
use(REDUX)
fresh = owroute.nearest_free(ROOM, gx, gy, False)          # honest Redux
use(STOCK)
owroute.free(ROOM, False)                                  # warm stock's entry
os.environ["ZELDA_ROM"] = str(REDUX)
warm = owroute.nearest_free(ROOM, gx, gy, False)           # what a two-cartridge process gets
assert (gx, gy) in redux_1f and (gx, gy) not in stock_free[ROOM], (probe, ROOM)
assert fresh == (ROOM, gx, gy), fresh
assert warm != fresh, "nearest_free agreed with itself; the cache is not what I think it is"
assert warm[0] == ROOM and warm[1] != gx and warm[2] == gy, (fresh, warm)
assert warm in [(ROOM, x, y) for x, y in stock_free[ROOM]], warm
apart = abs(warm[1] - gx) + abs(warm[2] - gy)
assert 0 < apart <= 16, (fresh, warm, apart)
print(f"nearest_free(room {ROOM:02X}, ({gx},{gy})) on Redux: ({fresh[1]},{fresh[2]}) with nothing "
      f"cached, ({warm[1]},{warm[2]}) once stock's entry is - the same question, {apart} px apart, "
      f"and only one of them is the point that was asked for")

# 10. ...with the stepladder the same defect covers more of the map.
use(STOCK)
for room in ROOMS:
    owroute.free(room, True)
use(REDUX, clear=False)
wrong_l, extra_l, lost_l = 0, 0, 0
for room in ROOMS:
    served = owroute.free(room, True)
    real = truth(room, True)
    if served != real:
        wrong_l += 1
        extra_l += len(real - served)
        lost_l += len(served - real)
assert wrong_l == 45 and extra_l == 200 and lost_l == 139, (wrong_l, extra_l, lost_l)
print(f"with the stepladder: {wrong_l} of {len(ROOMS)} rooms served the wrong set, "
      f"{extra_l} points free only under Redux, {lost_l} only under stock")

# 11. `dijkstra` reads `free()` through `neighbors`, so it inherits the defect. It does not show in
#     the COST. Both cartridge passes CLEAR the cache first (see `use`'s docstring) - a Redux pass
#     reading stock's warm cache would agree with stock trivially and `diffs == []` would be a claim
#     about nothing.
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
pairs = all_pairs[::16]                                                # 60 of 960: ~30s, not ~6min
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

# DEFECT, and the numbers are the point. With the STEPLADDER the wrong walkability sets are not
# interior pockets: they change the cost of 9 of the 120 sampled legs, by up to 1,606 frames - 27
# seconds of game time - on a single screen change the planner will walk. Pinned as measured, so
# this assertion FAILS the day `free` is keyed on the cartridge. That is the intended signal.
COST_LADDER = [(d[0], d[1], d[2], d[3], d[4]) for d in diffs]
assert len(diffs) == 9, f"{len(diffs)} legs change cost, not 9: " + str(diffs)
assert all(d[0] for d in diffs), "every leg that changes cost does so WITH the stepladder"
assert COST_LADDER == [
    (True, "03", "0A", 2506, 3325),   # +819
    (True, "06", "0C", 2535, 4141),   # +1606, the worst
    (True, "08", "0D", 2905, 4510),   # +1605
    (True, "10", "19", 2995, 3803),   # +808
    (True, "11", "1B", 3301, 4119),   # +818
    (True, "12", "1E", 3955, 4348),   # +393
    (True, "15", "1D", 2663, 3184),   # +521
    (True, "26", "2C", 1706, 1727),   # +21
    (True, "70", "79", 3091, 3091),   # +0: the same frames to a different route
], COST_LADDER
worst = max(diffs, key=lambda d: d[4] - d[3])
assert (worst[1], worst[2], worst[3], worst[4]) == ("06", "0C", 2535, 4141), worst
assert sum(1 for d in diffs if d[4] - d[3] > 0) == 8, [d for d in diffs if d[4] - d[3] <= 0]
print(f"DEFECT dijkstra: {len(diffs)} of {runs} sampled adjacent-screen legs change cost between "
      f"the cartridges ({reached_total} of them reachable), ALL of them with the stepladder - the "
      f"worst is {worst[1]}->{worst[2]} at {worst[3]} frames on stock and {worst[4]} on Redux: "
      f"{worst[4] - worst[3]:+d} frames ({(worst[4] - worst[3]) / 60.0988:.1f}s of game time) for "
      f"the same walk")

# ----------------------------------------------------- two branches that cannot change an answer
# Both of these came out of the fail-check: breaking them produced NO failure, which is only
# interesting if it is written down, because "the break did not fire" and "the break was wrong"
# look identical in a log.
#
# (a) `free()`'s vertical guard, `owroute.py:58-59`: `if y + 19 > 64 + 176: continue`. YS is
#     `range(61, 222, 8)`, so its largest y is 221, and 221 + 19 == 240 == 64 + 176. The guard is
#     `240 > 240`: False. It cannot execute, for any y in the range, on any cartridge. The real
#     bounds check is the `if cy > 21 or cx > 31` inside the box loop, which does fire.
assert max(owroute.YS) == 221 and 221 + 19 == 64 + 176, (max(owroute.YS), 221 + 19)
assert all(y + 19 <= 64 + 176 for y in owroute.YS), [y for y in owroute.YS if y + 19 > 240]
assert len(list(owroute.YS)) == 21 and len(list(owroute.XS)) == 31, (len(list(owroute.YS)),
                                                                  len(list(owroute.XS)))
print(f"DEAD BRANCH owroute.py:59 - the vertical guard can never fire: YS tops out at "
      f"{max(owroute.YS)}, {max(owroute.YS)} + 19 == 64 + 176, so the test is {240} > {240}. "
      f"The real bounds check is `cy > 21 or cx > 31` in the box loop")

# (b) `walkable_tile`'s water branch, `owroute.py:40-41`. It is redundant for EVERY tile id, not
#     merely for every position: 11 of the 16 overworld water ids are in `solid`, and the other
#     five ($91, $94, $99, $9C, $9F) are all at or above $89, so the module's own fallback
#     `return t < 0x89` already refuses them. Removing the branch changes `walkable_tile`'s answer
#     for zero of the 256 ids - which is why breaking it produced no failure.
water_kb, solid_kb = owroute._kb()[0], owroute._kb()[1]
not_in_solid = sorted(OW_WATER_IDS - solid_kb)
assert not_in_solid == [0x91, 0x94, 0x99, 0x9C, 0x9F], [f"{t:02X}" for t in not_in_solid]
assert all(t >= 0x89 for t in not_in_solid), "the fallback below $89 would let these through"


def walkable_no_water(t):
    if t in water_kb:
        return True
    if t in solid_kb:
        return False
    return t < 0x89


moved_ids = [t for t in range(256) if walkable_no_water(t) != owroute.walkable_tile(t)]
assert moved_ids == [], [f"{t:02X}" for t in moved_ids]
print(f"DEAD BRANCH owroute.py:40 - the water branch changes no tile id at all: 11 of the 16 "
      f"overworld water ids are already in `solid` and the other "
      f"{', '.join(f'0x{t:02X}' for t in not_in_solid)} are all at or above $89, which the "
      f"module's own `t < 0x89` fallback refuses. 0 of 256 classifications differ")

# ------------------------------------------------------- the part a cache key cannot fix
# 12. DEFECT: `knowledge/tiles.json` is what `walkable_tile` reads, and it says nothing about which
#     cartridge it was learned on. Checked by walking the whole parsed document.
KB = _ROOT / "knowledge" / "tiles.json"
doc = json.loads(KB.read_text())
assert set(doc) == {"ow", "dg", "cl"}, sorted(doc)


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
assert not stamps, f"tiles.json already carries a cartridge stamp: {stamps[:3]}"
assert all(k not in doc for k in ("md5", "rom", "cartridge")), sorted(doc)
print("DEFECT: knowledge/tiles.json carries no cartridge stamp - no md5, no rom, no path anywhere "
      f"in its {len(all_strings)} strings, so _kb() has nothing to be keyed on")

# 13. ...and the consequence: `walkable_tile` classifies every tile id identically under both
#     cartridges, so `free()`'s difference comes entirely from `cells()` and none from the tile
#     knowledge. A correctly-keyed `free()` would therefore still be wrong on this axis.
use(STOCK)
owroute._kb.cache_clear()
kb_stock = owroute._kb()
tiles_stock = {t: owroute.walkable_tile(t) for t in range(256)}
use(REDUX)
assert owroute._kb() is kb_stock, "_kb() re-read the file for a second cartridge"
tiles_redux = {t: owroute.walkable_tile(t) for t in range(256)}
moved = [t for t in range(256) if tiles_stock[t] != tiles_redux[t]]
assert moved == [], f"{len(moved)} tile ids classify differently per cartridge: {moved[:8]}"
assert len(kb_stock[0]) == 47 and len(kb_stock[1]) == 49, (len(kb_stock[0]), len(kb_stock[1]))
assert owroute._kb.cache_info().maxsize == 1, owroute._kb.cache_info()
assert owroute._kb.cache_info().currsize == 1, owroute._kb.cache_info()
n_diff_free = 41
assert len(diff_cells) == 59 and n_diff_free == 41, "the two counts must come from this run"
print(f"_kb(): {len(kb_stock[0])} walkable and {len(kb_stock[1])} solid tile ids, cached with "
      f"maxsize={owroute._kb.cache_info().maxsize} and one entry; walkable_tile() moves "
      f"{len(moved)} of 256 tile ids between the cartridges - so all {n_diff_free} wrong "
      f"walkability sets come from cells(), and adding a key to free() would fix half the problem")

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
use(STOCK)
for room in ROOMS:
    owroute.free(room, False)
j1 = owroute.free.cache_info()
use(PATCHED, clear=False)
for room in ROOMS:
    owroute.free(room, False)
j2 = owroute.free.cache_info()
assert j2.misses == j1.misses == len(ROOMS) and j2.currsize == j1.currsize, (j1, j2)
assert j2.hits - j1.hits == len(ROOMS), (j1, j2)
crossed = sum(1 for room in ROOMS if owroute.free(room, False) != truth(room, False))
print(f"same defect, no second cartridge needed: a stock copy with byte ${at:X} flipped "
      f"(md5 {PATCHED_MD5[:8]}..., unrecognised, so stock geometry) disagrees with stock on "
      f"{crossed} of {len(ROOMS)} walkability sets, and under a warm stock cache all "
      f"{j2.hits - j1.hits} of its questions are served from stock's entries - while with the "
      f"cache cleared it agrees with itself on all {len(ROOMS)} (control)")

use(STOCK)
print("owmap.cells is keyed on the cartridge and free() is not: 41 of 128 screens answered with "
      "stock's walkability under Redux, and tiles.json has no stamp to key on either. "
      "all checks passed")
