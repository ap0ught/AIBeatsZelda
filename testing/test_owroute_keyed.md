# `test_owroute_keyed.py`

`owroute`'s caches carry the cartridge, and its tile knowledge says which cartridge it learned on.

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

---

    python3 testing/test_owroute_keyed.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- writes `states/`
- writes a file

## Why this still matters

Cited by production code. These comments are where the numbers came from,
so if this script's method is wrong, the constant is wrong too:

- ``zelda/overworld.py`:25` - # stock's learned walkability (HANDOVER F2, testing/test_owroute_keyed.py).
- ``zelda/owroute.py`:26` - particular cartridge; only a walk of that cartridge settles it. See testing/test_owroute_keyed.py."""

## See also

- [`probe_sword.py`](probe_sword.md)
- [`probe_old_man.py`](probe_old_man.md)
- [`probe_hc47.py`](probe_hc47.md)
- [`probe_hc.py`](probe_hc.md)

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
