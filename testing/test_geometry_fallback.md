# `test_geometry_fallback.py`

The hole: an unknown cartridge is handed the stock geometry, and nothing says so.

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

---

    python3 testing/test_geometry_fallback.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once
- writes a file

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
