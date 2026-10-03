# `test_convergence.py`

The search's other early stop: convergence, the heart floor that overrides it, and the patience arithmetic.

    python3 testing/test_convergence.py

`testing/test_search_machinery.py:51` does `search.CONVERGE[0] = False` at import, so the eight
checks in that file measure the accept-after cap "and nothing else". Nothing anywhere re-enables it.
That leaves `search.py:615-651` - the convergence stop **and** the `HEART_FLOOR` suppression built
to override it - unexecuted in the whole suite, and `testing/test_value_of.py` says so in its own
docstring: "it is the largest untested mechanism in the search and it should be the next one."

It matters more than an ordinary gap, because the suppression exists because of a measured loss. On
2026-10-02 five consecutive segments between the heart rock and the White Sword banked a line that
gave half a heart away, every one of them because three of four scouts produced the same length and
`parallel_search` counted that as settled:

    ow1_38   4.0/4 -> 3.0/4   3 scouts at 208, 217, 227 frames; converged on attempt 4

and `journal/49-five-windows-and-a-black-one.md:92-127` records what five half-hearts cost: the
White Sword then failed 60 of 60 with "approach: died". Convergence "counts FRAMES and nothing
else, on purpose" - and the floor is the only thing standing between a frame count and a decision
about health.

The second half of this file is about the OTHER thing `test_value_of.py` flags: its
`attempts0 == 30` assertion would pass identically if the patience arithmetic were wrong, because
nothing checks *which* limit applied. So every row of the tiering table below computes the limit
from the four rules in `search.py:688-703`, names which rule won, and asserts the observed attempt
count equals it. Change `FIGHT_PATIENCE` from 1.0 and the 593-frame row fails; invert a `>=` and a
row fails. That is the fix.

Eleven checks, each printing the number or the string it established:

  A. CONVERGE  1. the dial is one process-wide element and its default is ON    6. the comparison is
     2. a flat plateau over four scouts CONVERGES, and says so once            `<`, not `<=`: a best
     3. ...on a MAJORITY (3 or 4 of 4), never on unanimity, and a search            exactly at the
        where two scouts agree does not                                        floor converges
     4. the window is CONVERGE_TOL frames on the BEST's length, read        7. `min(floor, h0)`: a
        from the dial and named in the message                                     segment that BEGAN
     5. DEFECT-guard: the floor refuses convergence, says why exactly             below the floor
        once, and the search goes on                                              converges anyway
                                                                      8. ...and once a line does
                                                                          reach the floor,
                                                                          convergence is allowed

  B. the patience tiering, with WHICH limit pinned                            10. HEARTS_FREE and
     9. fifteen rows, each naming the rule that won                                 JUST_GET_THROUGH
                                                                            stop at the FIRST
  C.                                                                    11. nothing at all stops a
     - the dials are restored in a finally, so the suite's order                     search with no
       cannot matter                                                          success in it

WHAT IT DOES NOT CLAIM.

* **`testing/test_search_machinery.py` is NOT modified.** Its `CONVERGE[0] = False` is left exactly
  as it is. Each test file here is a script run as its own process (`testing/run_all.py` makes that
  explicit), so the mutation cannot reach this file, and this file turns the dial ON itself and
  puts it back in a `finally`. The two ways to do this were weighed: editing the existing file would
  have made check order matter, because it sets the dial at import and a later check would inherit
  whatever a previous one left. Saving and restoring here keeps the two files independent, and the
  brief's preference for that is right for a suite that someone will run by hand in a different
  order on a Tuesday.

* **The convergence cases use four scout THREADS, and two facts about them are load-bearing.** A
  fake attempt returns instantly, so one worker can take every attempt index before the others are
  ever scheduled - the GIL, not a bug - and the policies `time.sleep(0.001)` to hand it over, the
  same device `test_search_machinery.py:210-215` uses. Even so, WHICH scout runs WHICH attempt is
  not controllable, so nothing here asserts which one did. Every assertion is on the BEST, on the
  NUMBER of scouts inside the window (`near > len(scouts)/2` is `near >= 3` for four scouts, so the
  message can only ever say 3 or 4), and on whether a line exists at all - all of which are the
  same whichever scout got there first. The one thing that is schedule-dependent is the attempt
  number the stop lands on, and that is asserted only as an upper bound.

* **No emulator, and the hearts are written, not fought.** `State(hp=...)` sets the number the
  ranking prices. `search.value_of` and `HEART_VALUE` are `testing/test_value_of.py`'s; this file
  does not re-check that a heart is worth 1,800 frames, it only arranges hearts so the FLOOR
  comparison has something to refuse. `runner.py:88-132`'s account of the five half-hearts is a
  measurement with a real emulator in the room and is taken as given.

* **`CONVERGE_TOL[0]` is left at 20 and `HEART_FLOOR[0]` at 0.0** after this file. Both are
  one-element lists that `segment()` sets per segment and that this file sets directly; nothing here
  implies a floor of 3.5 is in force for a real run - `runner.HEART_FLOOR` is a dict of 22 named
  segments, and `segment()` is what reads it.

* **The tiering table pins the arithmetic, not the policy behind it.** `MORE_SEARCH` is empty and
  retracted (`runner.py:143-154`) and `FIRST_SUCCESS` has two names; neither is exercised here.
  Nor is `PATIENCE` itself, which `runner.segment` multiplies by `MORE_SEARCH.get(name, 1.0)` before
  handing it over - so a segment's real limit is `patience` scaled by a dict that is empty, and the
  table's `patience=14` is that post-scaling number.

Run:  python3 testing/test_convergence.py

---

    python3 testing/test_convergence.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- **drives BizHawk** - replays, searches or steps frames

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
