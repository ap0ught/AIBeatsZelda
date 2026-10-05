# `test_geometry_redux.py`

The Redux row in `GEOMETRY`, and what it does and does not buy.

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

---

    python3 testing/test_geometry_redux.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once
- writes a file

## Why this still matters

Cited by production code. These comments are where the numbers came from,
so if this script's method is wrong, the constant is wrong too:

- ``zelda/profile.py`:33` - `testing/test_geometry_redux.py` asserts that no-op over all 128 screens rather than asserting it.

## See also

- [`test_owmap_conformance.py`](test_owmap_conformance.md)

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
