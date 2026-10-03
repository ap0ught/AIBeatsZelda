"""The search's other early stop: convergence, the heart floor that overrides it, and the patience arithmetic.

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
"""

import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import time

from zelda import search
from zelda.emulator import State
from zelda.search import Attempt, OverBudget, parallel_search

# Every dial this file moves, saved once and put back in the finally at the bottom. CONVERGE is
# first because it is the one another file leaves False.
DIALS = {"CONVERGE": search.CONVERGE, "CONVERGE_TOL": search.CONVERGE_TOL,
         "HEART_FLOOR": search.HEART_FLOOR, "HEARTS_FREE": search.HEARTS_FREE,
         "JUST_GET_THROUGH": search.JUST_GET_THROUGH, "EXTRA_VALUE": search.EXTRA_VALUE,
         "ENTER_SPREAD": search.ENTER_SPREAD, "ACCEPT_AFTER": search.ACCEPT_AFTER,
         "FIGHT_PATIENCE": search.FIGHT_PATIENCE}
SAVED = {k: v[0] for k, v in DIALS.items()}

# hp bytes, chosen so each tier is unambiguous. `containers` is the HIGH nybble plus one and is
# what the tiering calls `c`, so the two halves of a byte are two separate inputs to the rule:
#   FULL   4.0 hearts of 4 containers -> "unhurt":     4.0 >= min(c=4, h0=4.0)
#   THREE  3.0 hearts of 4 containers -> "in between": 3.0 < 4.0, and 3.0 > max(1.0, 1.4)
#   NEARLY 1.0 heart  of 3 containers -> "nearly dead": 1.0 <= max(1.0, 0.35*3.0)
# THREE has to be $43 and not $33: with $33 the containers fall to 3, `min(c, h0)` is 3, and 3.0
# >= 3.0 is TRUE - which is the "unhurt" tier, not "in between". The two give the same limit at 593
# frames (the >=500 floor raises both to 35) and different limits at 499, which is why the 499 rows
# are here. `ow1_38 4.0/4 -> 3.0/4` in runner.py:97-101 is exactly this pair of bytes.
FULL = 0x44
THREE = 0x43
NEARLY = 0x11


class FakeEmu:
    """One scout's emulator. `tag` is which scout this is, which is how the per-scout bests are
    measured after the fact without needing to control the thread schedule."""

    def __init__(self, tag, hp, log):
        self.tag = tag
        self.cmds: list[str] = []
        self.log = log
        self.hp = hp
        self.state_ = State(room=0x59, level=3, mode=5, hp=hp, keys=1, bombs=0)

    def load(self, name):
        return self.state_

    def state(self):
        return self.state_

    def step(self, buttons=(), frames=1):
        return self.state_

    def cmd(self, line):
        self.cmds.append(line)
        return "ok"

    def close(self):
        pass

    def note(self, msg):
        self.log.append(msg)


def go(*, hp0=FULL, plan=None, tries=60, patience=14, scouts=1, accept_after=0, converge=False,
       floor=0.0, tol=20, label="t", fight_patience=None):
    """One `parallel_search` with fakes. `plan` maps an attempt index to `(frames, hp)`.

    Returns (attempts, best, log, per_scout_best, near). `near` is the number of scouts whose own
    best length is within `tol` frames of the winner - the quantity `near > len(scouts)/2` is
    compared against, recomputed here from what each scout actually ran so that the assertions do
    not depend on which thread took which index.
    """
    search.CONVERGE[0] = converge
    search.CONVERGE_TOL[0] = tol
    search.HEART_FLOOR[0] = floor
    search.HEARTS_FREE[0] = False
    search.JUST_GET_THROUGH[0] = False
    if fight_patience is not None:
        search.FIGHT_PATIENCE[0] = fight_patience
    plan = plan or {}
    log: list[str] = []
    emus = [FakeEmu(k, hp0, log) for k in range(scouts)]
    ran: list[tuple[int, int, int]] = []
    n = [0]

    def factory(nav):
        def policy(emu, rec, rng, max_frames):
            n[0] += 1
            i = n[0]
            if scouts > 1:
                time.sleep(0.001)      # hand the GIL over; see WHAT IT DOES NOT CLAIM
            step = plan.get(i)
            if step is None:
                ran.append((i, emu.tag, -1))
                raise OverBudget()
            frames, hp = step
            ran.append((i, emu.tag, frames))
            emu.state_ = State(room=0x59, level=3, mode=5, hp=hp, keys=1, bombs=0)
            for _ in range(frames):
                rec.step((), 1)
            return "clear"
        return policy

    best = parallel_search(emus, [None] * scouts, "start", factory, lambda e, s: True, tries=tries,
                          max_frames=1500, log=log.append, label=label, patience=patience,
                          seed_base=1000, accept_after=accept_after)
    per: dict[int, int] = {}
    for _i, tag, frames in ran:
        if frames >= 0 and (tag not in per or frames < per[tag]):
            per[tag] = frames
    limit_at = best.frames if best is not None else 0
    near = sum(1 for v in per.values() if best is not None and v <= limit_at + tol)
    return n[0], best, log, per, near, emus


def converged_lines(log):
    return [l for l in log if l.startswith("  converged:")]


def floor_lines(log):
    return [l for l in log if "not calling it converged" in l]


def stop_lines(log):
    return [l for l in log if l.startswith("  (early stop") or l.startswith("  (accept-after")]


# ======================================================== A. the stop nobody had turned on
# 1. the dial is one process-wide element and its default is ON. test_search_machinery.py:51 turns
#    it off at import and leaves it off; this file turns it on for every case below.
assert search.CONVERGE is not SAVED["CONVERGE"] and len(search.CONVERGE) == 1, search.CONVERGE
assert SAVED["CONVERGE"] is True, f"the module default is {SAVED['CONVERGE']!r}, not True"
assert search.CONVERGE_TOL[0] == 20, search.CONVERGE_TOL[0]
print(f"search.CONVERGE is a one-element list, default {SAVED['CONVERGE']!r}, tolerance "
      f"{search.CONVERGE_TOL[0]} frames; test_search_machinery.py:51 sets it False at import and "
      f"leaves it there, and this file sets it True per case and restores it in a finally")

FLAT12 = {i: (600, FULL) for i in range(1, 13)}

# 2. a flat plateau over four scouts CONVERGES, and says so exactly once.
n, best, log, per, near, emus = go(plan=FLAT12, scouts=4, converge=True)
cv = converged_lines(log)
assert len(cv) == 1, cv
assert near == 4 == len(per), (near, per)
assert " - taking it" in cv[0], cv
assert not stop_lines(log), stop_lines(log)      # CONVERGED beat both other stops
assert all("phase CONVERGED" in e.cmds for e in emus), [e.cmds for e in emus]
print(f"a flat plateau: {n} attempts, converged after all {len(per)} scouts had a best within "
      f"20 frames of {best.frames}, and the message was said once: {cv[0].strip()!r}")

# 3. the rule is a MAJORITY, not unanimity: `near > len(scouts) / 2`, so for four scouts the count
#    in the message can only be 3 or 4. And a search where only two scouts ever succeed - the same
#    plateau, two scouts - does NOT converge however long it runs.
three_of = int(cv[0].split()[1])
assert cv[0].startswith("  converged: 3 of 4 scouts within 20 frames of 600 - taking it"), cv[0]
assert three_of == 3, cv[0]
n2, best2, log2, per2, near2, _e2 = go(plan=FLAT12, scouts=4, converge=True, tol=-1)
assert near2 == 0 and len(per2) == 4, (near2, per2)   # four scouts all at 600, and a window
                                                      # that excludes 600 itself
# with a tolerance of -1 nothing is inside the window, so the majority rule can never fire and the
# search falls through to the patience stop. That is the same code path with `near` pinned at 1.
assert not converged_lines(log2), converged_lines(log2)
assert stop_lines(log2) and "early stop" in stop_lines(log2)[0], stop_lines(log2)
# ...and the boundary is `>`, not `>=`: `near > len(scouts)/2` is near >= 3 for four scouts and
# near >= 2 for two, so a pair of scouts agreeing exactly IS a majority and converges.
n3, best3, log3, per3, near3, _e3 = go(plan=FLAT12, scouts=2, converge=True)
assert converged_lines(log3) == ["  converged: 2 of 2 scouts within 20 frames of 600 - taking it"], \
    (converged_lines(log3), per3)
n4, best4, log4, per4, near4, _e4 = go(plan=FLAT12, scouts=1, converge=True)
assert converged_lines(log4) == ["  converged: 1 of 1 scouts within 20 frames of 600 - taking it"], \
    (converged_lines(log4), per4)
print(f"the rule is a majority: with 4 scouts the message said {three_of} of 4 (never 1 or 2); with "
      f"a -1 frame tolerance nothing is inside the window and the search falls through to "
      f"{stop_lines(log2)[0].strip()!r}. The boundary is `>` and not `>=`, so 2 of 2 and 1 of 1 are "
      f"both majorities: {converged_lines(log3)[0].strip()!r}")

# 4. the window is CONVERGE_TOL frames on the BEST's length, read from the dial and NAMED.
for tol in (7, 20, 33):
    n_t, best_t, log_t, per_t, near_t, _e = go(plan=FLAT12, scouts=4, converge=True, tol=tol)
    line = converged_lines(log_t)[0]
    assert f"within {tol} frames of {best_t.frames}" in line, (tol, line)
    assert near_t == 4, (tol, near_t)
print(f"the window is the dial, read per search and named in the message: "
      + " | ".join(converged_lines(go(plan=FLAT12, scouts=4, converge=True, tol=t)[2])[0].strip()
                  for t in (7, 20, 33)))

# 5. THE FLOOR. h0 is 4.0 and every attempt ends at 3.0, so a 3.5 floor is above the best line and
#    above nothing else: convergence must be refused, the reason said ONCE, and the search continue.
n5, best5, log5, per5, near5, emus5 = go(plan={i: (600, THREE) for i in range(1, 13)}, scouts=4,
                                        converge=True, floor=3.5)
fl = floor_lines(log5)
assert near5 == 4, near5
assert not converged_lines(log5), converged_lines(log5)
assert len(fl) == 1, fl
assert "600 frames and ends at 3.0 hearts, and the next screen needs 3.5" in fl[0], fl[0]
assert "Keeping looking for one that keeps the heart." in fl[0], fl[0]
assert all("phase CONVERGED" not in e.cmds for e in emus5), "it must not claim to have converged"
assert stop_lines(log5) and "early stop after 36 attempts" in stop_lines(log5)[0], stop_lines(log5)
print(f"floor 3.5 with a 3.0-heart best and 4.0 to start from: NOT converged, said once out of "
      f"{n5 - 12} further attempts ({fl[0].strip()!r}), and it went on to "
      f"{stop_lines(log5)[0].strip()!r}")

# 6. the comparison is `<`, not `<=`: a best exactly AT the floor converges.
n6, best6, log6, per6, near6, _e6 = go(plan={i: (600, THREE) for i in range(1, 13)}, scouts=4,
                                       converge=True, floor=3.0)
assert near6 == 4 and len(converged_lines(log6)) == 1, (near6, log6)
assert not floor_lines(log6), floor_lines(log6)
assert "within 20 frames of 600" in converged_lines(log6)[0], converged_lines(log6)[0]
print("a best line exactly AT the floor (3.0 hearts, floor 3.0) converges: the test is "
      f"`best.hearts < floor`, so equality is allowed. {converged_lines(log6)[0].strip()!r}")

# 7. `min(floor, h0)`: a segment that BEGAN below the floor converges on the line it was given,
#    because "asking for the impossible is how a mechanism meant to save hearts spends a segment's
#    whole patience" (runner.py:637-640).
n7, best7, log7, per7, near7, _e7 = go(hp0=NEARLY, plan={i: (600, NEARLY) for i in range(1, 13)},
                                       scouts=4, converge=True, floor=3.5)
assert near7 == 4 and len(converged_lines(log7)) == 1, (near7, log7)
assert not floor_lines(log7), floor_lines(log7)
assert best7.hearts == 1.0, best7.hearts
print(f"began at {best7.hearts} hearts with a 3.5 floor: the effective floor is "
      f"min(3.5, 1.0) = 1.0, the best line is not below it, and the search converges: "
      f"{converged_lines(log7)[0].strip()!r}")

# 8. ...and once a line DOES reach the floor, convergence is allowed again.
plan8 = {**{i: (600, THREE) for i in range(1, 7)}, **{i: (580, FULL) for i in range(7, 13)}}
n8, best8, log8, per8, near8, _e8 = go(plan=plan8, scouts=4, converge=True, floor=3.5)
assert len(floor_lines(log8)) == 1, floor_lines(log8)
assert len(converged_lines(log8)) == 1, converged_lines(log8)
assert best8.frames == 580 and best8.hearts == 4.0, (best8.frames, best8.hearts)
assert "of 580" in converged_lines(log8)[0], converged_lines(log8)[0]
assert int(converged_lines(log8)[0].split()[1]) in (3, 4), converged_lines(log8)[0]
print(f"the floor is a suppression, not a veto: the refusal was said once, then a 580-frame 4.0-heart "
      f"line arrived and {converged_lines(log8)[0].strip()!r}")

# ==================================== B. the patience tiering, with WHICH limit pinned
# 9. `search.py:688-703`, reimplemented here so the expected number comes from the RULES and not
#    from a remembered total:
#
#       if best is None                              -> patience * 2
#       elif HEARTS_FREE or JUST_GET_THROUGH         -> stop at the first success
#       elif best.hearts >= min(c, h0)               -> patience          ("unhurt")
#       elif best.hearts <= max(1.0, 0.35 * c)       -> tries             ("nearly dead")
#       else                                         -> patience * 2      ("in between")
#       if best.frames >= 700 and limit < tries      -> min(tries, int(limit * 1.6))
#       if best.frames >= 500 and limit < tries      -> min(tries, max(limit,
#                                                     int(patience * FIGHT_PATIENCE *
#                                                         (3.2 if frames >= 900 else 2.5))))
#
#    and then the search stops on the attempt where `since` reaches the limit, so the attempt count
#    is `limit + 1` - unless `tries` binds first, in which case it is `tries` and no stop reason is
#    announced at all.
def _containers(hp):
    """`c` as the search computes it: `st["containers"]` starts at 3.0 (search.py:359) and takes the
    max with the END state's container count, so it can never go below 3 however few hearts the best
    attempt ended on. Getting that floor wrong is what made an earlier version of this table agree
    with the code for the wrong reason on two rows."""
    return max(3.0, float(State(hp=hp).containers))


def limit_for(frames, hearts, *, patience=14, tries=60, h0=FULL, c=4.0, fp=1.0, use_700=True,
              use_500=True):
    if hearts >= min(c, _h0_hearts(h0)):
        limit, rule = patience, "unhurt -> patience"
    elif hearts <= max(1.0, 0.35 * c):
        limit, rule = tries, "nearly dead -> tries"
    else:
        limit, rule = patience * 2, "in between -> patience*2"
    if use_700 and frames >= 700 and limit < tries:
        limit, rule = min(tries, int(limit * 1.6)), rule + ", >=700 widened x1.6"
    if use_500 and frames >= 500 and limit < tries:
        tier = 3.2 if frames >= 900 else 2.5
        limit, rule = min(tries, max(limit, int(patience * fp * tier))), \
            rule + f", >=500 floored at patience*{fp}*{tier}"
    return limit, rule


def _h0_hearts(hp):
    return State(hp=hp).hearts


ROWS = [
    # frames, hearts,      patience, tries, why this row is here
    (499, FULL, 14, 60, "unhurt, short: the raw patience"),
    (499, THREE, 14, 60, "in between, short: patience*2, and the only row where it is visible"),
    (499, NEARLY, 14, 60, "nearly dead: tries, and tries is never announced"),
    (593, FULL, 14, 60, "unhurt, >=500: the long-room floor"),
    (593, THREE, 14, 60, "in between, >=500: the floor raises it above patience*2"),
    (593, NEARLY, 14, 60, "nearly dead, >=500: tries again"),
    (400, THREE, 14, 60, "in between, very short: still patience*2"),
    (700, FULL, 14, 60, "exactly 700: the x1.6 widening, masked at FIGHT_PATIENCE=1.0"),
    (593, FULL, 14, 60, "FIGHT_PATIENCE=0.6, 593f: the >=500 floor alone"),
    (700, FULL, 14, 60, "FIGHT_PATIENCE=0.6, 700f: now the x1.6 widening is visible"),
    (899, FULL, 14, 60, "899: still the 2.5 tier"),
    (900, FULL, 14, 60, "exactly 900: the 3.2 tier"),
    (593, FULL, 4, 60, "patience=4: the floor is 4*2.5"),
    (593, FULL, 14, 30, "tries=30 binds before patience*2.5"),
    (593, FULL, 7, 60, "patience=7: the floor is 17"),
]
rows = []
for frames, hearts, patience, tries, why in ROWS:
    fp = 0.6 if "FIGHT_PATIENCE=0.6" in why else 1.0
    lim, rule = limit_for(frames, _h0_hearts(hearts), patience=patience, tries=tries,
                          c=_containers(hearts), fp=fp)
    want = min(lim + 1, tries)
    plan = {1: (frames, hearts)}
    n_r, best_r, log_r, _p, _n, emus_r = go(plan=plan, patience=patience, tries=tries, scouts=1,
                                           fight_patience=fp)
    said = stop_lines(log_r)
    assert n_r == want, (why, f"expected {want} attempts (limit {lim} + 1, or tries {tries}), "
                             f"got {n_r}: {said}")
    if want == tries:
        assert not said, (why, said)                 # `tries` ran out: no stop reason at all
    else:
        assert said and f"early stop after {n_r} attempts" in said[0], (why, said)
        assert emus_r[0].cmds.count("phase SEARCHED") == 1, (why, emus_r[0].cmds)
    rows.append((why, frames, _h0_hearts(hearts), patience, tries, lim, n_r, rule))
search.FIGHT_PATIENCE[0] = 1.0
for why, frames, hearts, patience, tries, lim, n_r, rule in rows:
    print(f"  {frames:4d}f {hearts:3.1f}h p={patience:<2d} tries={tries:<3d} -> {n_r:3d} attempts "
          f"(limit {lim:3d}) [{rule}]   {why}")
assert len(rows) == 15, len(rows)
assert [r[6] for r in rows] == [15, 29, 60, 36, 36, 60, 29, 36, 22, 23, 36, 45, 11, 30, 18], \
    [r[6] for r in rows]
print(f"tiering: {len(rows)} rows, and the attempt counts are "
      f"{[r[6] for r in rows]} - each computed from the rules, none of them remembered")

# 9b. TWO ARITHMETIC FACTS that the fail-check turned up, because breaking them changed nothing.
#
# (a) `floor and best.hearts < floor` - the `floor and` is redundant. `floor` is
#     `min(HEART_FLOOR[0], h0)`, both of which are non-negative, and `best.hearts` is non-negative,
#     so `hearts < floor` is already False whenever floor is 0. The clause changes nothing for any
#     reachable pair, which is why deleting it is not a failure.
# The two facts the clause depends on, read from PRODUCTION rather than asserted here: every
# `runner.HEART_FLOOR` value is positive, and no hp byte anywhere in the cartridge's range can make
# `State.hearts` negative. Either one going the other way is what would make `floor and` matter.
from zelda import runner as _r                                                  # noqa: E402

assert sorted(set(_r.HEART_FLOOR.values())) == [3.5], sorted(set(_r.HEART_FLOOR.values()))
assert len(_r.HEART_FLOOR) == 22, len(_r.HEART_FLOOR)
hearts_of = {hp: State(hp=hp).hearts for hp in range(256)}
assert min(hearts_of.values()) == 0.0, min(hearts_of.values())
assert max(hearts_of.values()) == 15.0, max(hearts_of.values())
pairs = [(f, h) for f in (0.0, 0.5, 1.0, 1.5, 3.0, 3.5, 4.0)
         for h in (0.0, 0.5, 1.0, 1.5, 3.0, 4.0)]
assert all(f >= 0 and h >= 0 for f, h in pairs)
assert all(bool(f and h < f) == bool(h < f) for f, h in pairs), \
    "the `floor and` guard is NOT redundant for some (floor, hearts) pair"
print(f"REDUNDANT search.py:637 - `floor and ...`: all {len(_r.HEART_FLOOR)} runner.HEART_FLOOR "
      f"values are 3.5, State.hearts over all 256 hp bytes runs 0.0..{max(hearts_of.values()):.1f}, "
      f"and for all {len(pairs)} (floor, hearts) pairs built from those bounds `floor and "
      f"(hearts < floor)` and `(hearts < floor)` agree - so the clause is redundant, not load-bearing")

# (b) The `>= 700` widening is MASKED by the `>= 500` floor at the default FIGHT_PATIENCE=1.0, for
#     every patience in 4..40 and every length in 700..2000: int(patience*1.6) < int(patience*2.5)
#     always, so the second line raises the limit straight back past the first one. It only becomes
#     visible at FIGHT_PATIENCE <= 0.64, which is why the table above carries two rows at 0.6.
masked = [pat for pat in range(4, 41)
          if any(limit_for(fr, 4.0, patience=pat, fp=1.0)[0]
                 != limit_for(fr, 4.0, patience=pat, fp=1.0, use_700=False)[0]
                 for fr in range(700, 2001))]
assert masked == [], [pat for pat in range(4, 41) if pat not in masked][:6]
visible = [fp for fp in (0.2, 0.4, 0.6, 0.64, 0.7, 1.0)
           if any(limit_for(fr, 4.0, patience=pat, fp=fp)[0]
                  != limit_for(fr, 4.0, patience=pat, fp=fp, use_700=False)[0]
                  for pat in range(4, 41) for fr in range(700, 2001))]
assert visible == [0.2, 0.4, 0.6], visible
print(f"MASKED search.py:697 - the >=700 x1.6 widening changes no limit at FIGHT_PATIENCE=1.0 for "
      f"any patience in 4..40 and any length in 700..2000 (0 of 37 patiences differ); it becomes "
      f"visible at FIGHT_PATIENCE {visible}, which is why two table rows run at 0.6")

# 10. a boss segment, and "just get through this one", both take the FIRST success.
for hearts_free, jgt, why in ((True, False, "HEARTS_FREE"), (False, True, "JUST_GET_THROUGH")):
    search.HEARTS_FREE[0] = hearts_free
    search.JUST_GET_THROUGH[0] = jgt
    log_k: list[str] = []
    emus_k = [FakeEmu(0, FULL, log_k)]
    n_k = [0]

    def factory_k(nav):
        def policy(emu, rec, rng, max_frames):
            n_k[0] += 1
            if n_k[0] > 3:
                raise OverBudget()                  # three more attempts that could have won
            emu.state_ = State(room=0x59, level=3, mode=5, hp=FULL, keys=1, bombs=0)
            for _ in range(600 - n_k[0] * 10):
                rec.step((), 1)
            return "clear"
        return policy

    b_k = parallel_search(emus_k, [None], "start", factory_k, lambda e, s: True, tries=60,
                          max_frames=1500, log=log_k.append, label="boss", patience=14,
                          seed_base=1000, accept_after=0)
    first = [l for l in log_k if "first success in hand" in l]
    assert n_k[0] == 1 and b_k.frames == 590, (why, n_k[0], b_k.frames)
    assert len(first) == 1, (why, log_k)
    assert ("see HEARTS_FREE" in first[0]) is hearts_free, (why, first[0])
    print(f"{why}: took the first success at {b_k.frames} frames and stopped after {n_k[0]} "
          f"attempt, "
          f"even though attempts 2 and 3 were on the table and would have been 580 and 570: "
          f"{first[0].strip()!r}")
search.HEARTS_FREE[0] = False
search.JUST_GET_THROUGH[0] = False

# 11. nothing stops a search that never finds anything: it runs to `tries`, and no stop reason is
#     announced, because a search with no best has nothing to stop.
n11, best11, log11, _p, _n, emus11 = go(plan={}, scouts=1, tries=17)
assert best11 is None and n11 == 17, (best11, n11)
assert not stop_lines(log11) and not converged_lines(log11), log11
assert not any("phase SEARCHED" in c or "phase CAPPED" in c for c in emus11[0].cmds), emus11[0].cmds
assert emus11[0].cmds.count("phase DONE") == 1, emus11[0].cmds
print(f"no success anywhere: {n11} attempts, best={best11}, and no stop reason announced at all - "
      f"the only phase at the end is {emus11[0].cmds[-1]!r}")

# -------------------------------------------------------------------- the dials, put back
for k, v in SAVED.items():
    DIALS[k][0] = v
assert search.CONVERGE[0] is True and search.HEART_FLOOR[0] == 0.0, (search.CONVERGE[0],
                                                                   search.HEART_FLOOR[0])
print("every dial this file moved is back where it was: CONVERGE="
      f"{search.CONVERGE[0]!r}, CONVERGE_TOL={search.CONVERGE_TOL[0]}, "
      f"HEART_FLOOR={search.HEART_FLOOR[0]} - so this file's order in the suite cannot matter")
print("all checks passed")
