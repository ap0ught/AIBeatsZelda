# `test_owroute_cartridge.py`

Two cartridges in one process: `owmap.cells` is keyed on the cartridge, and `owroute.free` is not.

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

---

    python3 testing/test_owroute_cartridge.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once
- writes a file

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
