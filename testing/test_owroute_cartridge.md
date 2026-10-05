# `test_owroute_cartridge.py`

Two cartridges in one process: every cache that answers a question about the overworld is keyed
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

---

    python3 testing/test_owroute_cartridge.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once
- writes a file

## Why this still matters

Cited by production code. These comments are where the numbers came from,
so if this script's method is wrong, the constant is wrong too:

- ``zelda/owroute.py`:18` - (testing/test_owroute_cartridge.py). `owmap.py:86,108` were already migrated; this module was not.

## See also

- [`test_owroute_keyed.py`](test_owroute_keyed.md)

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
