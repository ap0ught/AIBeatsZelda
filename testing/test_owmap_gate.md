# `test_owmap_gate.py`

`python3 -m zelda.owmap` is a gate: it says which cartridge, all the damage, and exits non-zero.

    python3 testing/test_owmap_gate.py

HANDOVER §5 blocker 3. `zelda/owmap.py:check()` is the only end-to-end validator of the geometry
decode. It walks `knowledge/rooms.json` - every overworld screen the bot has actually stood on -
re-decodes each one from the cartridge on disk, and diffs the two grids cell by cell.

**It was not a gate.** `owmap.py:166-167` returns a tuple, `owmap.py:170-174` is the whole of
`__main__`, and there was no `sys.exit` in it. One flipped byte at `$19D0F` gives:

```
98 walked overworld screens, 49 decode exactly
   77: 440 cells differ, e.g. (r0,c0) seen d8 decoded 8e, ...
MODULE EXIT=0
```

49 of 98 and 11,188 wrong cells, **exit 0**. And `diffs[:20]` printed 20 of the 49, so two thirds of
the damage was not even on the screen. It also printed neither the md5 nor whether the cartridge
was recognised - which is the ambiguity `journal/47` cost a day over.

Three things are now fixed, and this file asserts each of them against a **subprocess**, because the
thing being asserted is an exit status and a line of stdout. A subprocess is the only thing that can
observe either.

  * it prints `profile.describe()` first, so every number is next to the cartridge it came from;
  * it prints **every** failing screen, not the first 20;
  * it exits non-zero when a walk it should be able to trust did not decode - **for stock only**.

The last one is the delicate half and the reason this file exists. Redux is 53 of 98 and is
*expected* to be, because `knowledge/rooms.json` was recorded by walking stock's overworld. A gate
that failed on Redux would be a permanently red gate, and a permanently red gate gets skipped,
which is the failure this project keeps paying for. So the gate fires only where the knowledge base
and the cartridge are the same recorded thing:

| cartridge | knowledge base | gate |
|---|---|---|
| **stock** (`614fb308...`) | walked on stock | **non-zero if anything fails** |
| Redux | walked on *stock* | 0, and says why in as many words |
| any other md5 | neither | 0, and says *which* mismatch it found |

And the guard against that gate going soft: `ZELDA_REQUIRE_REDUX=1` turns a machine that has the
cartridge into one that insists, which is the device `testing/test_owmap_conformance.py` uses and
the reason for it.

Checks, each printing the number it established:

  A. stock       1. exit 0, and the md5 + "matched" are on stdout    5. the damage is COMPLETE:
                     2. 98/98 and every one equals `check()`                     all 49 failing screens
                                                                                are printed, not 20
  B. a broken    3. one flipped byte at ow_col_dir -> exit 1, 49/98   6. 11,188 wrong cells, and
                     cartridge                                    the count is in the output rather
                                                                                than computed by this file
  C. redux       4. exit 0 at 53/98, and the line says the           7. ZELDA_REQUIRE_REDUX=1 makes
                     knowledge base is stock's, so it is expected      it a hard failure instead
  D. honesty     8. a missing cartridge is an error, not a pass     9. `describe()` is on stdout for
                     9. ...and every cartridge's name appears                        every cartridge

WHAT IT DOES NOT CLAIM.

* **A green run here does NOT mean Redux works.** It means stock is perfect and Redux is 53/98,
  which `testing/test_owmap_conformance.py` pins in detail. Nothing here says a Redux ROM boots.

* **The 49/98 and 11,188 are a property of ONE flipped byte and are pinned on purpose.** They
  change if the flip, the offset or the geometry moves. That is the point: the number is the
  damage, and a gate that reports a fixed damage regardless of input is not a gate.

* **`11,188` and the journal's `11,240` disagree, and the journal is right to have corrected
  itself.** `journal/50` dead-end 8 says "$19D0F ^ $80 gives 11,188 and the eight masks on that one
  byte span 3,668 to 11,616. 49/98 with 11,188 and exit 0 is the measurement." This file flips
  `^ 0xFF`, which is one of those masks, and asserts 11,188 - matching the corrected figure rather
  than the earlier 11,240. If a future edit flips a different mask, this fails and the message says
  the mask is what moved.

* **`check()` itself is unchanged.** Only `__main__` is: the function is a library entry point that
  three test files call and that returns `(n, exact, diffs)`. Making it raise would have broken
  every caller, including the ones that want to *report* a shortfall rather than gate on it.

* **The gate fires on `exact != n`, not on a cell-count threshold.** "Every walked screen decodes"
  is the claim `knowledge/rooms.json` supports; a tolerance would be a threshold nobody chose.

Run:  python3 testing/test_owmap_gate.py

---

    python3 testing/test_owmap_gate.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once
- writes a file

## Why this still matters

Cited by production code. These comments are where the numbers came from,
so if this script's method is wrong, the constant is wrong too:

- ``zelda/explorer.py`:33` - # screen was added, which is the whole failure `testing/test_owmap_gate.py` check 8 exists
- ``zelda/owmap.py`:159` - with the same device `knowledge/tiles.json` carries; see `testing/test_owmap_gate.py`.

## See also

- [`test_owmap_conformance.py`](test_owmap_conformance.md)

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
