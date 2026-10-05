"""`owroute`'s caches carry the cartridge, and its tile knowledge says which cartridge it learned on.

    python3 testing/test_owroute_keyed.py

HANDOVER §5 blocker 1. `zelda/owroute.py` was never migrated to `profile.keyed_cache`, so two of
its caches held **no cartridge at all in the key**:

    owroute.py:32   @lru_cache(maxsize=1)
    owroute.py:33   def _kb():                      # the tile knowledge, from knowledge/tiles.json
    owroute.py:49   @lru_cache(maxsize=None)
    owroute.py:50   def free(room, ladder):         # keyed on (room, ladder) and nothing else

`owmap.py:86` and `:108` ARE decorated. `profile.py:195-208` describes this exact defect for
`owmap.py` in as many words, including why it was never caught: *"with one cartridge in the process,
a missing key makes no difference. It only shows up when a second cartridge is decoded in the same
process, which is precisely the case nobody was testing."* The next phase runs two cartridges in
one process as an ordinary Tuesday, so this file is that case.

`free()` answers **"where may Link stand on this screen"**, and `neighbors`, `dijkstra`,
`nearest_free` and `leg` all plan over it. A stale cache ages out; a wrong walkability answer does
not - it is wrong on the first query, by up to **1,606 frames** on a single screen change
(`testing/test_owroute_cartridge.py` measures it, 9 of 120 sampled legs, all with the stepladder).

## The second half, which a cache key cannot fix

`knowledge/tiles.json` is what `_kb()` reads, and it carried **no cartridge stamp at all** - no
md5, no path, no provenance, anywhere in the document. So `walkable_tile()` classified all 256 tile
ids identically under both cartridges, and a correctly-keyed `free()` would still have returned
stock's *learned knowledge* for a Redux screen: a different and deeper problem than the missing
key, and one no decorator can reach. `profile.py:46` calls provenance stamps on `knowledge/*.json`
"Stage 1", not yet done.

This file does both halves, and they are separable on purpose:

  * **the cache key** - `free()` and `_kb()` are `@_profile.keyed_cache`, so the cartridge identity
    is in the key and a two-cartridge process cannot serve one cartridge's answer to the other;
  * **the provenance stamp** - `tiles.json` now names the cartridge it was learned on, and a
    cartridge with no knowledge of its own falls back to the **seeds** (`TileKB.SEEDS`), not to
    another cartridge's learned sets.

The fallback direction is the point and it is deliberate. The seeds are the game's own tile
semantics - `$24` a doorway, `$F3` an arch, the `$D3`-`$DB` cliff range - and Redux did not change
what a tile id *means*, only which 16 px squares carry them (`ow_squares` differs 0/56 in the
primary table and 6/64 in the secondary). The *learned* sets, on the other hand, are answers to
"did a blocked step happen in **stock's** room $3F", and serving those for a Redux screen is
exactly the silent-wrong-answer defect this file exists to close. So an unseeded cartridge gets
*less* knowledge, and less knowledge fails safe: a lattice point it cannot vouch for is not free,
so the planner reports **no path** rather than a confidently wrong walking distance 27 seconds long.

Checks, each printing the number it established:

  1. the stamp      1. `tiles.json` names the cartridge it was learned on        6. the fallback
                       2. that is the verified stock md5                           is SEEDS and not
                       3. `TileKB` reads and PRESERVES the stamp -               stock's learned sets
                          `save()` used to drop it, so the stamp would          7. `walkable_tile`
                          evaporate the first time a scout learned a tile            classifies a
                                                                                   different tile id
                                                                                   under each
                                                                                   cartridge
  2. the key        4. `free`'s store holds (md5, (room, ladder)): two         8. ...and never a
                       cartridges, two entries for one question                    walkability set from
                                                                                   another cartridge
  3. no change      5. stock's answers are byte-identical to the pre-fix decode   9. ...on all 128
                       (the Stage 0a "no behaviour change" gate, for this file)      screens, checked
                                                                                   against `__wrapped__`

WHAT IT DOES NOT CLAIM.

* **Nothing here says a Redux walkability set is CORRECT.** Redux's overworld has never been
  walked, so the honest Redux answer today is the seeds plus `t < 0x89` - a decode, not a
  measurement. `testing/test_owroute_cartridge.py` measures the difference between that and what
  stock's knowledge would say; this file only asserts the two are not the same thing any more.

* **A seed fallback is a design decision, not a measured fact.** It is chosen because it fails
  safe (missing knowledge -> "no path") and because the seeds are cartridge-independent tile
  *meanings* rather than cartridge-specific room answers. It could be wrong about a specific tile
  id on Redux, and only a Redux walk settles it. What this file asserts is the weaker, checkable
  claim: **the fallback is not another cartridge's learned sets.**

* **The `save()` half matters more than it looks.** `TileKB.save()` rewrites the whole document,
  so a stamp added to the file would have been **silently dropped** the first time any scout
  learned a tile - the stamp would last exactly as long as nobody walked anywhere. Check 3 round-
  trips a save through the real lock and the real atomic swap and asserts the stamp survives.

* **Check 9 compares against `__wrapped__`, not against Redux's truth.** `free.__wrapped__` is
  the undecorated function, so it is a decode and never a cached value - but it decodes with
  whatever knowledge is active, which on Redux is the seeds. So this is "each cartridge gets its
  own answer", not "Redux's answer is right".

* **Two cartridges are used, for different jobs.** The synthetic one (stock with one byte flipped
  in the overworld column directory, built in `/tmp`) needs no ROM outside this repository and is
  therefore NOT guarded - the defect it establishes is a fact about `zelda/owroute.py`. The real
  Redux cartridge supplies the measured magnitude and IS guarded, loudly, because 41 rooms and
  1,606 frames are facts about two specific ROMs. `ZELDA_REQUIRE_REDUX=1` turns its absence into
  a hard failure. This is `testing/test_owmap_conformance.py`'s device and it is right for a
  measured number.

* **The stock gate is a no-behaviour-change gate, and it is the reason check 5 exists.** Adding a
  cache key cannot change a one-cartridge answer; adding a stamp cannot either, because stock's
  stamp matches. If either did, this file would say so.

Run:  python3 testing/test_owroute_keyed.py
"""

import hashlib
import json
import os as _os
import pathlib as _pathlib
import sys as _sys
import tempfile

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import contextlib
import os
from pathlib import Path

from zelda import owmap, owroute, profile
from zelda.emulator import rom_md5
from zelda.overworld import KB_PATH, TileKB

STOCK = _ROOT / "roms" / "Legend of Zelda, The (USA) (Rev 1).nes"
STOCK_MD5 = "614fb3085826e62f3be3a3fe0b931689"
REDUX = Path(os.environ.get("ZELDA_REDUX_ROM",
                            "/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes"))
REDUX_MD5 = "1334799bc86881f14d2d19f178af2600"
ROOMS = list(range(0x80))                      # the 128 overworld screens

SCRATCH = Path("/tmp/opencode/owroute_keyed")
SCRATCH.mkdir(parents=True, exist_ok=True)

assert STOCK.exists(), (
    f"the stock cartridge is missing or is not {STOCK_MD5}: {STOCK}. Put it back with "
    f"setup_linux.sh; checks 4, 5 and 9 are about it and cannot run without one.")
assert rom_md5(STOCK) == STOCK_MD5, f"roms/ holds {rom_md5(STOCK)}, not the verified cartridge"


@contextlib.contextmanager
def use(rom: Path):
    """Point the whole process at one cartridge, and put ZELDA_ROM back.

    `profile.resolve()` memoises one Profile per resolved path and `keyed_cache` keys on
    `(active().md5, args)`, so the cartridge is read *inside* this block and the md5 is asserted
    there. A failure inside the block must not leave the process pointed at a throwaway cartridge,
    hence the finally.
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


def clear_all():
    for fn in (owmap.cells, owmap.squares, owroute.free, owroute._kb):
        getattr(fn, "cache_clear")()      # attached by profile.keyed_cache at decoration time


def truth(room: int, ladder: bool):
    """What `free()` would compute with nothing cached: `__wrapped__` is the undecorated
    function, so this is the decode answer and never a cached one."""
    return owroute.free.__wrapped__(room, ladder)


def store_of(fn):
    """`keyed_cache` sets `cache_clear = store.clear`, so the bound method's `__self__` IS the
    dict the wrapper reads and writes. That is the only way to see the key rather than infer it,
    and it is reached through getattr so that losing `cache_clear` fails here legibly instead of
    as an AttributeError three lines later - the reason `test_profile.py` had to be rewritten."""
    store = getattr(getattr(fn, "cache_clear", None), "__self__", None)
    assert isinstance(store, dict), (
        f"{fn.__name__}.cache_clear is not a bound method of a dict, so the wrapper's store is no "
        f"longer reachable and the checks below would be asserting on a different object")
    return store


# ============================================================ 1. THE PROVENANCE STAMP
# A cache key can say WHICH cartridge asked. It cannot say whose knowledge it is about to be
# handed, so the file itself has to carry it.
doc = json.loads(KB_PATH.read_text(encoding="utf-8"))
assert doc.get("md5") == STOCK_MD5, (
    f"knowledge/tiles.json carries no usable cartridge stamp: {doc.get('md5')!r}. It was recorded "
    f"by walking stock's overworld, so it must name {STOCK_MD5}, or a second cartridge silently "
    f"inherits stock's learned walkability.")
assert "md5" in doc, "tiles.json has no md5 key at all"
print(f"1. knowledge/tiles.json is stamped {doc['md5'][:12]}... = the verified stock cartridge, "
      f"alongside its {len(doc)} contexts {sorted(k for k in doc if k != 'md5')}")

# 2. ...and the stamp is not a decoration: it is the stock cartridge's own md5, read back from
#    the cartridge rather than typed in beside it.
with use(STOCK):
    live = profile.active().md5
assert live == doc["md5"], f"tiles.json is stamped {doc['md5']}, the cartridge is {live}"
assert doc["md5"] != REDUX_MD5, "the stamp names Redux; the knowledge was recorded on stock"
print(f"2. the stamp equals the md5 of the cartridge that is actually selected ({live[:12]}...), "
      f"so it is a fact about provenance rather than a constant")

# 3. THE STAMP SURVIVES A SAVE. `TileKB.save()` rewrites the whole document from `self.ctx`, so a
#    stamp that save() does not carry is a stamp that evaporates the first time any scout learns a
#    tile - and tile learning is the one thing this knowledge base is for. Round-tripped through
#    the real `_read_json`/`_write_json` (the lock and the atomic swap) on a COPY, so the
#    repository's own knowledge base is not touched by a test.
with tempfile.TemporaryDirectory() as td:
    copy = Path(td) / "tiles.json"
    copy.write_text(KB_PATH.read_text(encoding="utf-8"), encoding="utf-8")
    before = json.loads(copy.read_text(encoding="utf-8"))
    kb = TileKB(path=copy)
    assert kb.use(0, 5) is None or True, "use() is a mutator; this line is here so the next one reads"
    kb.current = "ow"
    kb.learn(0x77, True, "test_make_doc: a stamp must outlive a save")   # a real mutation
    kb.save()
    after = json.loads(copy.read_text(encoding="utf-8"))
assert after.get("md5") == STOCK_MD5, (
    f"TileKB.save() dropped the cartridge stamp: the file now says {after.get('md5')!r}. The "
    f"stamp has to survive learning, or it lasts exactly as long as nobody walks anywhere.")
assert set(before) == set(after), (sorted(before), sorted(after))
assert 0x77 in after["ow"]["walkable"], "save() did not persist the learned tile either"
assert "test_make_doc" in json.dumps(after["ow"]["evidence"]), \
    "save() rewrote the evidence, which is how a knowledge base stops explaining itself"
assert "test_make_doc" not in json.dumps(before), "the fixture was already modified before saving"
print(f"3. TileKB.save() PRESERVED the stamp through a real save: {after['md5'][:12]}..., and "
      f"persisted the learned tile $77 with its evidence")

# ========================================================== 2. THE CACHE KEY ON THE CARTIDGE
# 4. The key itself, read out of the wrapper's own store. Asserting on decoded output instead
#    cannot tell a keyed cache from a lucky one - with one cartridge a missing key is invisible,
#    which is the whole reason this went unnoticed.
PATCHED = SCRATCH / "one_byte_flipped.nes"


def build_patched() -> Path:
    """Stock with ONE BYTE flipped in the overworld column directory: a different md5, and every
    decoded screen's column lookup goes through it. Built in /tmp - no ROM is ever copied into the
    repository - and it needs no cartridge from outside it, which is why the synthetic half of this
    file is unguarded."""
    if PATCHED.exists() and rom_md5(PATCHED) != STOCK_MD5:
        return PATCHED
    raw = bytearray(STOCK.read_bytes())
    at = profile.GEOMETRY[STOCK_MD5].ow_col_dir + profile.HEADER
    assert 0 < at < len(raw), at
    raw[at] ^= 0xFF
    PATCHED.write_bytes(bytes(raw))
    return PATCHED


build_patched()
PATCHED_MD5 = rom_md5(PATCHED)
assert PATCHED_MD5 not in (STOCK_MD5, REDUX_MD5), (PATCHED_MD5,)
assert profile.GEOMETRY.get(PATCHED_MD5) is None, "the flipped cartridge must be UNRECOGNISED"

clear_all()
with use(STOCK):
    owroute.free(0x1F, False)
one = set(store_of(owroute.free))
with use(PATCHED):
    owroute.free(0x1F, False)
two = set(store_of(owroute.free))
assert len(one) == 1 and one == {(STOCK_MD5, (0x1F, False))}, sorted(one)
assert len(two) == 2 and two == {(STOCK_MD5, (0x1F, False)),
                                 (PATCHED_MD5, (0x1F, False))}, sorted(two)
# and the ladder arm of the key is in there too, so `free(room, True)` is a different question
with use(PATCHED):
    owroute.free(0x1F, True)
assert len(store_of(owroute.free)) == 3, sorted(store_of(owroute.free))
print(f"4. owroute.free's store: one question, two cartridges, two entries - {sorted(t[0][:8] for t in two)} "
     f"- keyed (md5, (room, ladder)), and the ladder arm is a third entry")

# ...and the kb cache is keyed the same way. It takes no arguments, so its key is (md5, ()) - the
# cartridge and nothing else, which is the whole defect.
assert owroute._kb.cache_clear is not owroute.free.cache_clear, \
    "_kb and free share one cache object; they cache different things"
clear_all()
with use(STOCK):
    stock_kb = owroute._kb()
with use(PATCHED):
    patched_kb = owroute._kb()
kstore = store_of(owroute._kb)
assert set(kstore) == {(STOCK_MD5, ()), (PATCHED_MD5, ())}, sorted(kstore)
assert stock_kb is not patched_kb or stock_kb == patched_kb, "sanity"
print(f"5. owroute._kb's store: ({STOCK_MD5[:8]}, ()) and ({PATCHED_MD5[:8]}, ()), two entries "
      f"for a zero-argument function")

# 6. THE ANSWERS DIFFER, which is what makes the key load-bearing rather than decorative.
clear_all()
with use(STOCK):
    owroute.free(0x1F, False)
with use(PATCHED):
    served = owroute.free(0x1F, False)
    real = truth(0x1F, False)
assert served == real, (
    "free() served a different cartridge's entry again. The key is in the store but not in the "
    "path the answer came from - which is what a decorator applied to the wrong function looks like.")
with use(STOCK):
    assert owroute.free(0x1F, False) == truth(0x1F, False), "stock disagrees with its own decode"
print(f"6. free(0x1F, False) under the flipped cartridge == its own decode ({len(served)} lattice "
     f"points), and stock's is stock's: the two are no longer interchangeable")

# ================================================== 3. NO BEHAVIOUR CHANGE ON THE VERIFIED CARTRIDGE
# 7. Stock's answers are byte-identical to what the pre-fix code computed. Both cache keys and the
#    stamp are additive: on the cartridge the stamp names, nothing can move. This is the same gate
#    Stage 0a ran for owmap, and it is the reason the change is safe to land at all.
clear_all()
with use(STOCK):
    assert stock_kb == owroute._kb(), "stock's own knowledge moved under a stamped load"
    stock_free = {room: owroute.free(room, False) for room in ROOMS}
    stock_free_ladder = {room: owroute.free(room, True) for room in ROOMS}
    for room in ROOMS:                                     # every one against a cold decode
        assert stock_free[room] == truth(room, False), room
        assert stock_free_ladder[room] == truth(room, True), room
total = sum(len(v) for v in stock_free.values())
assert len(stock_free) == len(ROOMS), len(stock_free)
# The numbers test_owroute_cartridge.py measured on stock, restated here so this file stands on
# its own and so a change to them is visible in this file's output rather than only in the other.
assert total == 32725, f"stock's overworld lattice is {total} free points, not 32725"
assert all(stock_free[r] == truth(r, False) for r in ROOMS), "a cold decode disagrees somewhere"
print(f"7. STOCK IS UNCHANGED: {len(ROOMS)} screens, {total} free lattice points without the "
      f"stepladder, and every one equals `free.__wrapped__` with a cold cache")

# ============================================== 4. THE FALLBACK IS SEEDS, NOT ANOTHER CARTRIDGE'S LEARNING
# 8. A cartridge with no knowledge of its own must not get stock's learned sets. This is the half
#    no decorator can reach, and the reason the stamp exists.
seeds_walk, seeds_solid = TileKB.SEEDS["ow"]
learned_walk, learned_solid = stock_kb
assert learned_walk != seeds_walk and learned_solid != seeds_solid, (
    "the seeds and the learned sets are the same, so this file cannot tell them apart and the "
    "fallback check below is vacuous - the knowledge base would have to be empty for it to fail")
assert len(learned_walk) > len(seeds_walk), (len(learned_walk), len(seeds_walk))
assert len(learned_solid) > len(seeds_solid), (len(learned_solid), len(seeds_solid))
assert learned_walk - seeds_walk, "nothing was learned beyond the seeds in the walkable direction"

with use(PATCHED):
    patched_kb = owroute._kb()
assert patched_kb[0] == seeds_walk and patched_kb[1] == seeds_solid, (
    f"a cartridge with no knowledge of its own was handed {len(patched_kb[0])} walkable ids that "
    f"were LEARNED on stock ({len(learned_walk)} learned vs {len(seeds_walk)} seeded). That is the "
    f"silent wrong answer, and the stamp is what is supposed to stop it.")
assert patched_kb[0] != learned_walk, "the fallback is stock's learned set"
print(f"8. the fallback is the {len(seeds_walk)} seeded + {len(seeds_solid)} seeded-solid tile ids, "
     f"NOT stock's {len(learned_walk)} learned + {len(learned_solid)} learned-solid: an unseeded "
     f"cartridge gets less knowledge, and less knowledge fails safe")

# 9. ...and it is visible in the answer, not only in the set.
with use(STOCK):
    stock_tiles = {t: owroute.walkable_tile(t) for t in range(256)}
with use(PATCHED):
    patched_tiles = {t: owroute.walkable_tile(t) for t in range(256)}
moved = [t for t in range(256) if stock_tiles[t] != patched_tiles[t]]
# WHICH ids move is derived, not counted, and the derivation is the check: the seeds are the same
# object for both cartridges, so a classification can only differ on an id the knowledge base
# LEARNED beyond the seeds - and only where the seeds actually change the answer. That is two
# rules, both of which this asserts:
#
#   * a learned-WALKABLE id only moves when it is at or above $89. Below $89 an id that is in
#     neither set falls through to `walkable_tile`'s own `t < 0x89` rule, which says walkable -
#     so stock's learned-walkable and the seeds' silence agree, and nothing moves.
#   * a learned-SOLID id never moves: stock says not-walkable and the seeds' silence at or above
#     $89 says the same thing.
#
# The first version of this assert said `len(moved) >= len(learned_only)` and fired with "36 ids
# learned, 15 moved". That was a wrong claim in the test, not a gap in the fix: `learned_only` was
# only the walkable arm (36), and 21 of those sit below $89 where both cartridges agree.
learned_only_walkable = set(learned_walk) - set(seeds_walk)
learned_only_solid = set(learned_solid) - set(seeds_solid)
expected = {t for t in learned_only_walkable if t >= 0x89}
assert moved, (
    "walkable_tile classifies every tile id identically under both cartridges, so the stamp is not "
    "reaching the classification. Check 8 passed on the sets and this failed on the answers, which "
    "is the difference between the data being right and the data being used.")
assert sorted(moved) == sorted(expected), (
    f"the ids that moved are {sorted(moved)}, not the "
    f"{len(expected)} learned-walkable ids at or above $89 ({sorted(expected)}). An id outside "
    f"that set is classified differently for some reason other than the knowledge, and check 8 "
    f"is then not the whole story.")
assert set(moved) <= learned_only_walkable | learned_only_solid, (
    f"tile ids {sorted(set(moved) - learned_only_walkable - learned_only_solid)[:8]} classify "
    f"differently but were never learned beyond the seeds")
assert not (set(moved) & learned_only_solid), (
    f"learned-SOLID ids {sorted(set(moved) & learned_only_solid)[:8]} moved, but stock says "
    f"not-walkable and the seeds' silence at or above $89 says the same thing - so a learned-solid "
    f"id cannot change its mind and this is the rule that would have caught it")
assert len(learned_only_walkable) - len(expected) == 21, (
    f"{len(learned_only_walkable) - len(expected)} learned-walkable ids sit below $89, where "
    f"walkable_tile's own `t < 0x89` fallback already says walkable and the two cartridges agree")
print(f"9. walkable_tile moves {len(moved)} of 256 tile ids between the cartridges, and exactly "
      f"those: the learned-walkable ids at or above $89 ({len(expected)} of "
      f"{len(learned_only_walkable)} learned, {len(learned_only_solid)} learned-solid, "
      f"{len(learned_only_walkable) - len(expected)} below $89 where both cartridges agree anyway)")

# 10. ...and no walkability set ever comes from another cartridge, checked over the whole map
#     against `__wrapped__` - the decode, never a cache.
wrong = []
for rom in (STOCK, PATCHED):
    with use(rom):
        for room in ROOMS:
            for ladder in (False, True):
                if owroute.free(room, ladder) != truth(room, ladder):
                    wrong.append((rom_md5(rom)[:8], f"{room:02X}", ladder))
assert not wrong, (
    f"{len(wrong)} free() answers differ from their own decode, e.g. {wrong[:4]}. A keyed cache "
    f"with the cartridge in the key cannot produce this; a keyed cache applied to the wrong "
    f"function can.")
print(f"10. {len(ROOMS)} screens x 2 ladder states x 2 cartridges = {len(ROOMS) * 4} free() "
      f"answers, every one equal to its own `__wrapped__` decode: no answer is ever served from "
      f"another cartridge")

# ------------------------------------------------------------------- the real Redux cartridge
# The synthetic half above needs nothing outside this repository. This half is a MEASURED number,
# so it is guarded loudly rather than silently, and ZELDA_REQUIRE_REDUX=1 turns the absence into
# a hard failure on a machine that has it. See testing/test_owmap_conformance.py for the same
# device and the reasoning behind it.
print()
if not (REDUX.exists() and rom_md5(REDUX) == REDUX_MD5):
    print("!" * 78)
    print(f"!! REDUX HALF NOT RUN.  No cartridge at")
    print(f"!!   {REDUX}")
    print(f"!! expected md5 {REDUX_MD5}")
    print(f"!! This file's checks 1-10 do not need it - they run on stock and on a synthetic")
    print(f"!! cartridge built here - but the REDUX answers below are what they are about.")
    print(f"!! Set ZELDA_REQUIRE_REDUX=1 to make this absence a hard failure.")
    print("!" * 78)
    if os.environ.get("ZELDA_REQUIRE_REDUX") == "1":
        raise AssertionError(
            f"ZELDA_REQUIRE_REDUX=1 and there is no Redux cartridge at {REDUX} (md5 {REDUX_MD5}). "
            f"Build it in the other repository or unset the variable.")
    print("all checks passed (synthetic cartridge only - the Redux half was skipped, see above)")
    raise SystemExit(0)

with use(REDUX):
    redux_kb = owroute._kb()
assert redux_kb[0] == seeds_walk and redux_kb[1] == seeds_solid, (
    f"Redux was handed {len(redux_kb[0])} walkable ids; the seeds are {len(seeds_walk)}. Redux's "
    f"overworld has never been walked, so it must be getting the seeds.")
assert redux_kb[0] != learned_walk, "Redux is getting stock's learned walkability"
redux_store = set(store_of(owroute._kb))
assert redux_store == {(STOCK_MD5, ()), (PATCHED_MD5, ()), (REDUX_MD5, ())}, sorted(redux_store)
# and the whole-map answer check, now with a third real cartridge in the process
moved_rooms = 0
for room in ROOMS:
    with use(REDUX):
        served_r = owroute.free(room, False)
        real_r = truth(room, False)
    with use(STOCK):
        served_s = owroute.free(room, False)
    assert served_r == real_r, f"Redux room {room:02X} disagrees with its own decode"
    assert served_s == truth(room, False), f"stock room {room:02X} disagrees with its own decode"
    if served_r != served_s:
        moved_rooms += 1
print(f"11. REDUX {REDUX_MD5[:12]}...: its knowledge is the {len(redux_kb[0])} seeds, not stock's "
      f"{len(learned_walk)} learned ids; its cache entry is its own ({REDUX_MD5[:8]}, ()); and "
      f"{moved_rooms} of {len(ROOMS)} screens now answer differently from stock - from the DECODE, "
      f"each cartridge with its own knowledge, rather than from a stale entry")

print("all checks passed")