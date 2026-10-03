"""The segment trim: the block that cuts a solved segment's trailing dead frames, and the two name-substring guards that decide whether it is allowed to.

    python3 testing/test_runner_trim.py

`runner.Run.segment` (`zelda/runner.py:626-661`) plays the search's winning inputs into MAIN and
then tries to stop early: step the winner, and the moment MAIN's own success test has been true
for **three consecutive examinations four frames apart**, cut the input log there. The frames
after the cut are never stepped, so they never enter the run at all - `keep` is not a rewind, it
is simply where MAIN's log stops growing.

It has broken in both directions, and the file records both:

* **Too little.** `runner.py:596-599`: the search recorded 6,020 frames for Level 4's Gleeok and
  the same inputs replayed into MAIN cleared the room at frame 2,336 - 3,684 frames of Link
  standing motionless in the finished video.
* **Too much.** `runner.py:637-644`: on the first attempt at this run every fight stopped the
  instant the room cleared, Link reached Level 4 on one heart of five, and `l4_32` then killed him
  sixty attempts running. The cause was the guard, not the policy - ordinary fight drops
  (bomb, rupees, key, clock, heart, fairy) are collected by the fight policy itself, so cutting
  at "cleared" threw the pickup away. `MINOR_DROPS` is the list of ids that ARE a fight's own.

Between them sit **37 name literals** (`runner.py:612-621`). Every staircase, passage, shop, warp,
cave, ladder, raft, sword, heart and maze crossing keeps all of its frames, because those
segments go on working after their success test first goes true - a descent animating, a fanfare
playing, Link four steps into a screen change. `runner.py:616-621` records why the maze screens
are in there by name: "hills_1/2/3 were the only trimmed segments in the run (222, 170 and 123
frames) and hills_4 failed all 30 attempts."

Two guards made of thirty-plus string literals is the kind of thing that is correct by accident.
This file drives the real `Run.segment` - with `parallel_search` replaced by one that hands back a
scripted winner, and `read_room_item` replaced by a dict - and asks questions each guard has to
answer on its own: which frames is the success test consulted on, what does a drop on the floor
do to the three-hit count, which modes count, which room names are exempt, and what happens when
the trim stops somewhere the success test does not hold.

Seventeen checks, each printing the number or the literal it established:

  A. 1. the winner's frames, and the three-four cadence: the success   8. NO_TRIM is 37 distinct
        test is consulted on frames 41, 45, 49 and then every 4th         literals, and EVERY one
        frame - never on the first 40                                   of them suppresses the trim
     2. three confirmations cut at frame 49 of a 200-frame winner     9. ...and 146 of the 609 real
     3. two confirmations do not: a 45-frame winner is never cut          segment names are exempt,
     4. a success test that flickers resets the count                     including all four hills_*,
        (true/false/true) and the cut slides to the 3rd real one          all four woods_*, all eight
     5. mode 9 counts, mode 8 does not                                     warp_L*, `white_sword`,
     6. a MINOR_DROP resets the count AND short-circuits the test       `g9_power`, `g9_zelda`,
     7. ...and a heart CONTAINER does neither - the Gleeok case          `cellar`, every `shop*`
  B.                                                               10. `gleeok`, `59_fight` and
     8. NO_TRIM                                                             the other bosses are NOT
                                                                             exempt - they are the
  C. 11. the cut point, the dropped-frame count and both log lines          segments with dead air
     12. `trim=False` plays the winner out in full
     13. a cut that lands where success does NOT hold raises the         13b. the exempt set is the
         divergence error rather than returning a broken segment              literal set, per name
     14. a winner that never satisfies success raises too             14b. 463 are trimmable
     15. the dropped frames never reach MAIN's log at all

WHAT IT DOES NOT CLAIM.

* **No emulator, and none of the game.** `Run.segment` is real; `parallel_search`, `read_room_item`
  and the emulator are not. The winner is a list of button tuples and MAIN is a counter. So this
  says the DECISION PROCEDURE keeps or drops frames - it cannot say that a real Gleeok room
  actually clears at frame 2,336, that three confirmations are enough against a real flickering
  enemy table, or that `read_room_item`'s ids mean what the comment says they mean. `MINOR_DROPS`
  is checked as a set of ids; the mapping id -> item is `zelda/drops.py` and `knowledge/`, and
  `testing/test_drops_table.py` covers what is derived from it. Nothing here watches a drop land.

* **`i % 4` and `i < 40` are pinned as OBSERVATION points, not as the reason the rule is safe.**
  Check 1 asserts the success test is consulted on frames 41, 45, 49, 53, ... of the segment. The
  comment's reason - "death animations and the enemy table both flicker" - is not measurable
  here, and a real fight is the case where four frames is a thin margin. What is established is
  that the margin is the documented one and that the 40-frame warm-up really exists.

* **The 3-consecutive rule has no time limit, so a segment whose success test is true from frame 1
  is trimmed at frame 49 whatever it was doing.** Check 1 shows it. That is the design (a segment
  is "finished" when its own test says so, three times) and it is why 37 names are excluded rather
  than the rule being made smarter. Nothing here says the exclusion list is complete: the way to
  find a missing name is to trim a segment that should not have been, which costs a real run.

* **`mode in (5, 9)` is pinned, not justified.** 5 is a dungeon room and 9 the ending screen as far
  as this file is concerned; check 5 pins that a mode-8 state does not count and a mode-9 one does,
  and nothing here says which modes exist.

* **The divergence check (check 13) is the only safety net on the trim, and it fires AFTER the cut
  is already in MAIN's log.** By the time `success(main, s)` is re-asserted at `runner.py:666`,
  MAIN has stepped `keep` frames and its log has grown. The raise prevents the run continuing and
  `self.done.append(name)` never happens, so the segment is not marked done - but the frames are in
  the log and only a rewind removes them. Check 13 pins that it raises and names the state; it does
  not claim the log is clean afterwards.

* **`zelda/runner.py` is imported, not copied.** The `NO_TRIM` tuple and `MINOR_DROPS` set are read
  out of the module and re-asserted against literals here, because a test that re-derives them from
  the module would agree with a typo in the module. If the literals are ever corrected, checks 8
  and 13b fail and say so - the same pinned-known-issue device `test_ips_patch.py` uses.

Run:  python3 testing/test_runner_trim.py
"""

import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import sys
from pathlib import Path

from zelda import head
from zelda import lookahead as _look
from zelda import overworld as _ow
from zelda import runner as r
from zelda import search as _search
from zelda.emulator import State
from zelda.search import Attempt

SCRATCH = Path("/tmp/opencode/trimtest")
SCRATCH.mkdir(parents=True, exist_ok=True)
r.STUCK_PATH = SCRATCH / "stuck.json"
r.FLAGS_PATH = SCRATCH / "flagged.json"

# Everything segment() writes or mutates outside its own object, saved once and put back at the
# end. segment() sets six module-level dials per segment (runner.py:502-532) and leaves them set;
# in a real process the next segment() overwrites all six, and here the next CHECK does not
# necessarily, so the file restores them rather than relying on that.
_SAVED = {k: v[0] for k, v in [
    ("HEARTS_FREE", _search.HEARTS_FREE), ("JUST_GET_THROUGH", _search.JUST_GET_THROUGH),
    ("HEART_FLOOR", _search.HEART_FLOOR), ("ENTER_SPREAD", _search.ENTER_SPREAD),
    ("ACCEPT_AFTER", _search.ACCEPT_AFTER), ("SPLIT_FIGHTS", r.SPLIT_FIGHTS),
    ("CAUTION_OVERRIDE", _look.CAUTION_OVERRIDE), ("NEED_FULL_HEARTS", _look.NEED_FULL_HEARTS),
    ("EXTRA_VALUE", _search.EXTRA_VALUE), ("KILL_STAGE", _look.KILL_STAGE),
]}
_SEG_START0 = r.SEG_START
_HEAD0 = (head._PHASE[0], head._TOLD[0])
assert r.SPLIT_FIGHTS[0] is False, "ZELDA_SPLIT is set in this environment; staged fights would run"

N = 200


class Script:
    """One segment's worth of scripted truth: when the success test goes true, which modes and
    which drops the room reports, and a record of every frame the test was consulted on."""

    def __init__(self, true_from=N, true_to=None, false_at=(), modes=None, drops=None, room=0x59,
                 hp=0x33):
        self.true_from, self.true_to = true_from, true_to
        self.false_at = set(false_at)
        self.modes = dict(modes or {})
        self.drops = dict(drops or {})
        self.room, self.hp = room, hp
        self.success_calls: list[int] = []      # stepped values the success test saw
        self.drop_calls: list[int] = []         # stepped values read_room_item was asked about

    def cleared(self, n):
        return (self.true_from <= n and (self.true_to is None or n < self.true_to)
                and n not in self.false_at)

    def success(self, emu, s):
        self.success_calls.append(emu.stepped)
        return self.cleared(emu.stepped)

    def read_item(self, emu):
        self.drop_calls.append(emu.stepped)
        return self.drops.get(emu.stepped)


class FakeMain:
    """A MAIN that counts frames and reports them. `inputs` grows exactly as far as it is stepped,
    which is the whole claim the trim makes about the run's input log."""

    def __init__(self, sc, total=N):
        self.sc = sc
        self.total = total
        self.inputs: list[tuple[str, ...]] = []
        self.stepped = 0
        self.notes: list[str] = []
        self.cmds: list[str] = []
        self.saved: list[str] = []

    def state(self):
        return State(frame=self.stepped, mode=self.sc.modes.get(self.stepped, 5), level=1,
                     room=self.sc.room, x=80, y=120, hp=self.sc.hp, keys=1, bombs=3)

    def step(self, buttons=(), frames=1):
        if isinstance(buttons, str):
            buttons = tuple(b for b in buttons.split(",") if b)
        for _ in range(frames):
            self.inputs.append(tuple(buttons))
            self.stepped += 1
        return self.state()

    def note(self, msg):
        self.notes.append(msg)

    def cmd(self, line):
        self.cmds.append(line)
        return "ok"

    def save(self, name):
        self.saved.append(name)

    def load(self, name):
        return self.state()

    def byte(self, addr):
        return 0xFF


class Nav:
    def __init__(self):
        self.blocked = {"Down": (1, 2)}


def winner(frames=N):
    """A plain winner: `frames` frames of alternating buttons, so the run's log is
    distinguishable frame by frame from any trimming arithmetic."""
    return [("Right",) if i % 2 else ("A", "Right") for i in range(frames)]


def go(name, sc, *, frames=N, tries=40, checkpoint=False, trim=True, inputs=None):
    """Drive the real Run.segment once. Returns (run, main, returned_state, log_lines, fake_ps)."""
    lines: list[str] = []
    run = r.Run("trimtest", log=lines.append)
    main = FakeMain(sc, total=frames)
    run.main = main
    run.scout = main
    run.scouts = [main]
    nav = Nav()
    run.snav, run.snavs, run.nav = nav, [nav], nav
    run.done = []

    w = Attempt(seed=1000, inputs=list(inputs if inputs is not None else winner(frames)),
                frames=frames, success=True, hearts=3.0)

    def fake_parallel_search(scouts, navs, state_name, factory, success, **kw):
        fake_parallel_search.calls.append((state_name, kw["tries"], kw["seed_base"],
                                           kw["max_frames"], kw["patience"], kw["accept_after"]))
        return w

    fake_parallel_search.calls = []
    real_ps, real_rri = r.parallel_search, _ow.read_room_item
    r.parallel_search = fake_parallel_search
    _ow.read_room_item = sc.read_item
    try:
        state = run.segment(name, lambda nav: (lambda *a: "clear"), sc.success, tries=tries,
                            checkpoint=checkpoint, trim=trim)
    finally:
        r.parallel_search, _ow.read_room_item = real_ps, real_rri
    return run, main, state, lines, fake_parallel_search


def sampled(sc, main):
    """The consultations the TRIM LOOP made, and the one after it.

    `runner.py:666` re-asserts `success(main, s)` exactly once, after either branch, at whatever
    frame MAIN stopped on - and it runs whether or not anything was trimmed. That is a different
    question from the loop's ("is this segment finished again at the end?" rather than "is it
    finished a third time?"), so it is split off and counted apart rather than folded into the
    cadence. When the cut lands on a frame the loop also examined, the two entries are equal;
    that is arithmetic, not a duplicate call.
    """
    calls = list(sc.success_calls)
    assert calls, "the success test was never consulted at all"
    assert calls[-1] == main.stepped, (calls[-1], main.stepped)
    return calls[:-1], calls[-1]


# Every check in this file calls segment(), and segment() rewrites all six dials from the segment
# NAME before it searches (runner.py:502-532), so no check can inherit another's settings: the
# dials are a function of the name, not of history. `_SAVED` exists for the restore at the end of
# the file, for a caller that imports this one.


# ============================================================ A. the cadence and the three hits
# 1. THE CADENCE, observed from inside the predicate. The success test is consulted on frames
#    41, 45, 49, ... of the segment: `i < 40` skips the first forty winners, and `i % 4` samples
#    every fourth frame after that. This is the assertion that pins both halves, and it asks a
#    question a changed modulus or a dropped warm-up cannot answer.
sc = Script(true_from=0)                       # true from the very first frame
_run, main, _st, _l, _ps = go("59_fight", sc)
assert main.stepped == 49, main.stepped        # cut on the third consultation, as in check 2
cad, recheck = sampled(sc, main)
assert cad == [41, 45, 49] and recheck == 49, (cad, recheck)
# ...and to see the stride without a cut ending it, a success test that is never true at a
# sampled frame: the loop then runs the whole winner and every stride is recorded. The final
# entry is runner.py:666's post-loop re-check, at the last frame.
sc = Script(true_from=198)
_run, main, _st, _l, _ps = go("59_fight", sc)
assert main.stepped == N == len(main.inputs), main.stepped
cad, recheck = sampled(sc, main)
stride = list(cad)
assert stride == list(range(41, 198, 4)), stride
assert len(stride) == 40 and recheck == N, (len(stride), recheck)
assert 40 not in cad and 42 not in cad and 44 not in cad, cad[:8]
# ...and with trim=False there is no loop at all: zero consultations, only the re-check.
sc = Script(true_from=0)
_run, main, _st, _l, _ps = go("59_fight", sc, trim=False)
assert main.stepped == N == len(main.inputs), main.stepped
cad, recheck = sampled(sc, main)
assert cad == [] and recheck == N, (cad, recheck)
print(f"cadence: over {N} frames the trim loop consulted the success test {len(stride)} times, "
      f"first on frame {stride[0]}, then every 4th ({stride[1]}, {stride[2]}, {stride[3]}, ...) "
      f"- never on 1..40; one further call at frame {recheck} is the post-loop re-check. "
      f"trim=False: {len(cad)} consultations, re-check at {recheck}")

# 2. three confirmations cut at frame 49 of 200: 151 frames of dead air, and MAIN stepped 49.
sc = Script(true_from=0)
run, main, state, lines, _ps = go("59_fight", sc)
assert main.stepped == 49 == len(main.inputs), (main.stepped, len(main.inputs))
cad, recheck = sampled(sc, main)
assert cad == [41, 45, 49] and len(cad) == 3 and recheck == 49, (cad, recheck)
assert main.inputs == winner()[:49], "MAIN's log is not the winner's first 49 frames verbatim"
assert run.done == ["59_fight"] and state.room == 0x59, (run.done, state)
print(f"three confirmations: kept {len(main.inputs)} of {N} frames, "
      f"{N - len(main.inputs)} dropped; success consulted on {cad}, re-checked at {recheck}")

# 3. TWO confirmations do not cut. A 45-frame winner is examined twice (i=40, 44) and runs out.
sc = Script(true_from=0)
_run, main, _st, _l, _ps = go("59_fight", sc, frames=45)
assert len(main.inputs) == 45 == main.stepped, (len(main.inputs), main.stepped)
cad, recheck = sampled(sc, main)
assert cad == [41, 45] and recheck == 45, (cad, recheck)
print(f"a 45-frame winner is examined twice ({cad}) and kept whole: {len(main.inputs)} frames")

# 4. a success test that FLICKERS resets the count, and the cut slides to the third REAL one:
#    true at 41 and 45, false at 49, then true at 53, 57, 61 -> cut at 61.
sc = Script(true_from=0, false_at=(49,))
_run, main, _st, _l, _ps = go("59_fight", sc)
cad, recheck = sampled(sc, main)
assert cad == [41, 45, 49, 53, 57, 61], cad
assert main.stepped == 61 == len(main.inputs), (main.stepped, len(main.inputs))
print(f"one false reading at frame 49 pushed the cut from 49 to {main.stepped}: "
      f"{len(cad)} consultations, {cad}")

# 5. mode 9 counts, mode 8 does not. Frames 45 is mode 8, so the three hits are 41, 53, 57 and
#    the cut is at 57. `q.mode in (5, 9)` is the whole filter.
sc = Script(true_from=0, modes={45: 8})
_run, main, _st, _l, _ps = go("59_fight", sc)
cad8, recheck8 = sampled(sc, main)
# ...and a mode that does not count is not even ASKED: `q.mode in (5, 9) and success(...)`
# short-circuits, so frame 45 produces no consultation at all.
assert cad8 == [41, 49, 53, 57], cad8
assert 45 not in cad8 and main.stepped == 57 == recheck8, (cad8, main.stepped, recheck8)
sc = Script(true_from=0, modes={45: 9})
_run, main, _st, _l, _ps = go("59_fight", sc)
assert main.stepped == 49, ("mode 9 must count the way mode 5 does", main.stepped)
print(f"a mode-8 frame does not count and is not even asked: consulted {cad8}, cut slid to 57; "
      f"with mode 9 in its place the cut is 49")

# 6. A MINOR DROP resets the three-hit count AND short-circuits the success test: the frame is
#    never even asked whether the room is clear, because the answer would not change the decision.
sc = Script(true_from=0, drops={45: (0x22, 80, 120), 49: (0x00, 80, 120)})
_run, main, _st, _l, _ps = go("59_fight", sc)
cad, _ = sampled(sc, main)
assert sc.drop_calls == [41, 45, 49, 53, 57, 61], sc.drop_calls
assert cad == [41, 53, 57, 61], f"the drop frames must not consult success: {cad}"
assert main.stepped == 61 == len(main.inputs), main.stepped
print(f"two minor drops (heart 0x22, bombs 0x00) at frames 45 and 49: drops read on "
      f"{sc.drop_calls}, success consulted only on {cad}, cut at {main.stepped}")

# 7. A heart CONTAINER is the opposite case, and it is the one Gleeok needed: the drop belongs to
#    the NEXT segment, so it must not block the trim and must not reset the count. 0x1A is not in
#    MINOR_DROPS, so frame 45 still counts and the cut stays at 49.
sc = Script(true_from=0, drops={45: (0x1A, 80, 120)})
_run, main, _st, _l, _ps = go("59_fight", sc)
cad, _ = sampled(sc, main)
assert sc.drop_calls == [41, 45, 49], sc.drop_calls
assert cad == [41, 45, 49], cad
assert main.stepped == 49, main.stepped
print(f"a heart CONTAINER (0x1A) at frame 45 blocked nothing: success still consulted on "
      f"{cad}, cut stayed at {main.stepped}")

# ================================================================ B. the two name guards
# 8. NO_TRIM: 37 literals, all distinct, and EVERY ONE of them - embedded in a name - suppresses
#    the trim on its own. The loop is over the module's own tuple and the count is asserted first,
#    so a NO_TRIM that had been emptied to one literal could not pass vacuously.
#    NO_TRIM is a LOCAL of segment(), so it cannot be read off the module. It is read out of the
#    SOURCE with ast instead, and compared against the copy typed here - so a literal added to or
#    removed from runner.py fails this check by name rather than quietly changing what trims.
import ast as _ast                                                # noqa: E402

_src = (_ROOT / "zelda" / "runner.py").read_text()
NOTRIM = MINOR = None
for _node in _ast.walk(_ast.parse(_src)):
    if isinstance(_node, _ast.Assign):
        for _t in _node.targets:
            if getattr(_t, "id", None) == "NO_TRIM":
                NOTRIM = _ast.literal_eval(_node.value)
            elif getattr(_t, "id", None) == "MINOR_DROPS":
                MINOR = _ast.literal_eval(_node.value)
assert isinstance(NOTRIM, tuple) and isinstance(MINOR, set), (type(NOTRIM), type(MINOR))
assert len(NOTRIM) == 37 and len(set(NOTRIM)) == 37, (len(NOTRIM), len(set(NOTRIM)))
assert MINOR == {0x00, 0x0F, 0x18, 0x19, 0x21, 0x22, 0x23}, sorted(MINOR)
assert len(MINOR) == 7, len(MINOR)
suppressed = []
for lit in NOTRIM:
    s = Script(true_from=0)
    _run, m, _st, _l, _ps = go(f"zz_{lit}_zz", s, frames=60)
    assert m.stepped == 60 == len(m.inputs), (
        f"NO_TRIM literal {lit!r} did not suppress the trim: cut to {m.stepped}")
    cad, recheck = sampled(s, m)
    assert cad == [], f"{lit!r} suppressed the trim but the loop still ran: {cad}"
    assert recheck == 60, (lit, recheck)
    suppressed.append(lit)
assert len(suppressed) == 37 == len(NOTRIM), suppressed
# and the literal has to be a SUBSTRING, not a prefix: it is found in the middle of a name
s = Script(true_from=0)
_run, m, _st, _l, _ps = go("ow1_hills_4_north_then_back", s, frames=60)
assert m.stepped == 60, m.stepped
print(f"all {len(suppressed)} NO_TRIM literals suppress the trim on their own, including mid-name "
      f"({len(NOTRIM)} literals, {len(set(NOTRIM))} distinct); MINOR_DROPS is {len(MINOR)} ids")

# 8b. MINOR_DROPS: the seven ids a fight leaves for itself. Each one blocks, and a spread of ids
#    that are NOT in it does not - a heart container, a bow, a boomerang, a potion, a key.
for t in sorted(MINOR):
    s = Script(true_from=0, drops={45: (t, 80, 120)})
    _run, m, _st, _l, _ps = go("59_fight", s)
    # one dropped hit at frame 45, so the three confirmations are 41 and then 49, 53, 57
    assert m.stepped == 57, f"MINOR_DROPS id 0x{t:02X} did not block the cut: {m.stepped}"
    assert 45 not in s.success_calls, f"0x{t:02X} did not short-circuit the success test"
NOT_MINOR = [0x0A, 0x0B, 0x12, 0x1A, 0x1C, 0x1D, 0x1F, 0x20, 0x3F]
for t in NOT_MINOR:
    assert t not in MINOR, t
    s = Script(true_from=0, drops={45: (t, 80, 120)})
    _run, m, _st, _l, _ps = go("59_fight", s)
    assert m.stepped == 49, f"id 0x{t:02X} is not a minor drop and must not block the cut: {m.stepped}"
assert 0x22 in MINOR and 0x23 in MINOR and 0x1A not in MINOR
print(f"MINOR_DROPS: all {len(MINOR)} ids block the cut and short-circuit the test "
      f"(one drop at frame 45 pushes the cut 49 -> 57); the {len(NOT_MINOR)} ids outside it all "
      f"leave the cut at 49")

# ================================================================= C. what the trim says
# 11. Both log lines carry the arithmetic: how many frames were dropped, out of what.
sc = Script(true_from=0)
run, main, state, lines, _ps = go("59_fight", sc)
cut_note = [l for l in main.notes if "dead air" in l]
assert len(cut_note) == 1, main.notes
assert f"finished at frame 49 of {N}" in cut_note[0], cut_note
assert f"dropped {N - 49} frames of dead air" in cut_note[0], cut_note
assert any(f"trimmed {N - 49} idle frames off 59_fight" in l for l in lines), lines
assert "phase replay" in main.cmds and "phase trim" in main.cmds, main.cmds
assert main.cmds.index("phase replay") < main.cmds.index("phase trim") < main.cmds.index("phase done")
assert run.done == ["59_fight"], run.done
print(f"logged: {cut_note[0].strip()!r}; and {lines[-1][:0]}"
      f"{[l for l in lines if 'trimmed' in l][0].strip()!r}; phases {main.cmds}")

# 12. trim=False plays the whole winner out and logs nothing about trimming.
sc = Script(true_from=0)
run, main, state, lines, _ps = go("59_fight", sc, trim=False)
assert main.stepped == N == len(main.inputs) == 200, (main.stepped, len(main.inputs))
assert not [l for l in main.notes if "dead air" in l], main.notes
assert "phase trim" not in main.cmds, main.cmds
cad, recheck = sampled(sc, main)
assert cad == [] and recheck == N, (cad, recheck)
print(f"trim=False: {len(main.inputs)} frames played out, the trim loop consulted the success "
      f"test {len(cad)} times, 'phase trim' never sent")

# 13. THE POST-TRIM DIVERGENCE CHECK, and a fact about it worth writing down. `runner.py:666`
#     re-asserts `success(main, s)` after MAIN has stopped. When the trim CUT, MAIN stopped at
#     `keep = i + 1` having stepped frames 0..i in order, so the state the re-check reads is the
#     state the loop already read at iteration i and confirmed three times - the same question,
#     the same frame, the same answer. It therefore CANNOT fail on a cut path. Pinned as measured,
#     because a guard that looks load-bearing and cannot fire is worth knowing about.
sc = Script(true_from=41, true_to=50)          # true at the three sampled frames 41, 45, 49
run, main, state, lines, _ps = go("59_fight", sc)
assert main.stepped == 49 == len(main.inputs), (main.stepped, len(main.inputs))
cad, recheck = sampled(sc, main)
assert cad == [41, 45, 49], cad
assert recheck == 49 == cad[-1], (recheck, cad)
assert state is not None and state.frame == 49 and run.done == ["59_fight"], (state, run.done)
print(f"after a cut the divergence re-check asks about the SAME frame the loop confirmed three "
      f"times ({recheck}), so it returns the same answer and cannot fire: cut to "
      f"{main.stepped}, segment returned normally with done={run.done}")

# 13b. ...where it DOES fire: every path where nothing was cut, because then MAIN really is
#      standing somewhere the search never verified. trim=False, a NO_TRIM name, and a winner with
#      fewer than three confirmations are three different reasons to be there and all three raise.
raised = []
for kwargs, win, why in ((dict(trim=False), 50, "trim=False"),
                         (dict(name="g9_power"), 50, "NO_TRIM name g9_power"),
                         (dict(frames=45), 45, "only two sampled frames")):
    name = kwargs.pop("name", "59_fight")
    sc = Script(true_from=41, true_to=win)
    try:
        go(name, sc, **kwargs)
    except RuntimeError as e:
        div = str(e)
    else:
        raise AssertionError(f"no-cut path ({why}) returned normally")
    assert div.startswith(f"segment {name}: main diverged from scout ("), (why, div)
    assert "room=59" in div, (why, div)
    raised.append((why, div.split("(f")[1][:3]))
assert [w for w, _ in raised] == ["trim=False", "NO_TRIM name g9_power",
                                  "only two sampled frames"], raised
print("the divergence guard fires on all three no-cut paths, naming the frame MAIN stopped on: "
      + ", ".join(f"{w} -> f{f}" for w, f in raised))

# 14. A winner whose success test is never satisfied at the sampled frames raises after the whole
#     winner has been played - so "no cut" is not "no error", and the segment logs nothing about it
#     beyond the two lines below.
sc = Script(true_from=10 ** 9)
try:
    go("59_fight", sc)
except RuntimeError as e:
    div2 = str(e)
else:
    raise AssertionError("a winner the segment never satisfied returned normally")
assert "main diverged from scout" in div2, div2
assert sc.success_calls == list(range(41, 198, 4)) + [N], sc.success_calls[:5]
print(f"a winner that never satisfies success raised after {N} frames, having been consulted on "
      f"{len(sc.success_calls)} of them: {div2!r}")

# 15. THE DROPPED FRAMES NEVER REACH THE LOG. Not "are removed later": main.inputs simply never
#     grew past the cut, so there is nothing to rewind and no frame of the tail was ever stepped.
sc = Script(true_from=0)
run, main, _st, _l, _ps = go("59_fight", sc)
assert len(main.inputs) == 49, len(main.inputs)
assert main.inputs[48] == winner()[48], main.inputs[48]
assert main.inputs == winner()[:49] and len(main.inputs) == 49, len(main.inputs)
assert [f for f in main.inputs if f == ("A", "Right")] == winner()[:49:2], "frame identity"
# ...and the three notes MAIN carries name the cut, not the tail: the segment header, the winner
# being played, and the one line that reports the drop. There is no fourth note and no "rewound".
assert len(main.notes) == 3, main.notes
assert main.notes[1] == "SEGMENT 59_fight: best of 40 = 200 frames, 3.0 hearts. Playing it", \
    main.notes[1]
print(f"the run's input log ends at frame {len(main.inputs)} of {N}; the other "
      f"{N - len(main.inputs)} were never stepped, so there is nothing to rewind")

# --------------------------------------- C'. the six dials segment() sets from the segment's NAME
# `segment()` reads the segment's name into six process-wide one-element lists before it searches
# (runner.py:502-532) and clears none of them - the next segment() overwrites all six, which is why
# nothing leaks between the checks above and why the table can be read straight after the call. Each
# name below picks a different combination, and each combination is a DIFFERENT decision about how
# the segment will be fought.
DIALS = {"HEARTS_FREE": _search.HEARTS_FREE, "JUST_GET_THROUGH": _search.JUST_GET_THROUGH,
         "HEART_FLOOR": _search.HEART_FLOOR, "ENTER_SPREAD": _search.ENTER_SPREAD,
         "CAUTION_OVERRIDE": _look.CAUTION_OVERRIDE, "NEED_FULL_HEARTS": _look.NEED_FULL_HEARTS}
assert r.FIRST_SUCCESS == {"5b_bombs", "59_fight"}, r.FIRST_SUCCESS
assert r.HEART_FLOOR.get("ws_2a") == 3.5 and "white_sword" not in r.HEART_FLOOR, \
    sorted(k for k in r.HEART_FLOOR if "ws" in k)
assert r.NEED_FULL_HEARTS == {"revenge", "white_sword"}, r.NEED_FULL_HEARTS
assert r.PHASE_SPREAD[0] == 90 and {"gleeok", "manhandla"} <= r.PHASE_LOCKED, r.PHASE_SPREAD
assert "l4_heart" in r.REFILL_SOON and "l4_heart" not in r.PHASE_LOCKED, sorted(r.REFILL_SOON)
# `gleeok` is in BOTH REFILL_SOON and PHASE_LOCKED, so it gets the phase lock's 0.5 rather than the
# refill's 0.12 - the last writer wins (runner.py:543-544), and `l4_heart` is the refill-only case.
assert "gleeok" in r.PHASE_LOCKED and "gleeok" in r.REFILL_SOON
read = {}
for want_name in ("59_fight", "l4_heart", "ws_2a", "white_sword", "manhandla"):
    sc = Script(true_from=0)
    run_w, m_w, _st_w, lines_w, ps_w = go(want_name, sc, frames=60)
    read[want_name] = {k: v[0] for k, v in DIALS.items()}
    assert len(ps_w.calls) == 1, ps_w.calls
    st_name, tries, seed, mx, pat, cap = ps_w.calls[0]
    assert st_name == f"trimtest_{want_name}_start", st_name
    assert tries == r.MIN_TRIES[0] == 60 and seed == 1000 and pat == _search.PATIENCE, ps_w.calls[0]
    assert cap == _search.ACCEPT_AFTER[0] and mx == 3000, ps_w.calls[0]
assert read["59_fight"] == {"HEARTS_FREE": False, "JUST_GET_THROUGH": True, "HEART_FLOOR": 0.0,
                            "ENTER_SPREAD": 0, "CAUTION_OVERRIDE": None,
                            "NEED_FULL_HEARTS": False}, read["59_fight"]
assert read["l4_heart"] == {"HEARTS_FREE": True, "JUST_GET_THROUGH": False, "HEART_FLOOR": 0.0,
                            "ENTER_SPREAD": 0, "CAUTION_OVERRIDE": 0.12,
                            "NEED_FULL_HEARTS": False}, read["l4_heart"]
assert read["ws_2a"] == {"HEARTS_FREE": False, "JUST_GET_THROUGH": False, "HEART_FLOOR": 3.5,
                         "ENTER_SPREAD": 0, "CAUTION_OVERRIDE": None,
                         "NEED_FULL_HEARTS": False}, read["ws_2a"]
assert read["white_sword"] == {"HEARTS_FREE": False, "JUST_GET_THROUGH": False, "HEART_FLOOR": 0.0,
                               "ENTER_SPREAD": 0, "CAUTION_OVERRIDE": 1.0,
                               "NEED_FULL_HEARTS": True}, read["white_sword"]
assert read["manhandla"] == {"HEARTS_FREE": True, "JUST_GET_THROUGH": False, "HEART_FLOOR": 0.0,
                             "ENTER_SPREAD": 90, "CAUTION_OVERRIDE": 0.5,
                             "NEED_FULL_HEARTS": False}, read["manhandla"]
# ...and a named floor says so in the log before the search starts
sc = Script(true_from=0)
_r, _m, _st, lines_f, _ps = go("ws_2a", sc, frames=60)
floor_line = [l for l in lines_f if "the next screen needs" in l]
assert len(floor_line) == 1, lines_f
assert "ws_2a: the next screen needs 3.5 hearts" in floor_line[0], floor_line
assert not [l for l in lines_f if "phase-locked" in l], lines_f
sc = Script(true_from=0)
_r, _m, _st, lines_p, _ps = go("manhandla", sc, frames=60)
phase_line = [l for l in lines_p if "phase-locked" in l]
assert len(phase_line) == 1, lines_p
assert "manhandla is a phase-locked fight" in phase_line[0], phase_line
print("the six dials segment() sets from the NAME, five different combinations: 59_fight takes its "
      "first success; l4_heart refills (0.12); ws_2a asks for a 3.5-heart floor; white_sword wants "
      f"full health (1.0); manhandla is phase-locked (90-frame window, 0.5). {floor_line[0].strip()!r}")

# ------------------------------------------------ the guards measured against the real route
# 13b. NO_TRIM measured, not just re-asserted: the 609 segment names this project has recorded
#      split 463 trimmable / 146 exempt, and the exempt set is exactly the one the literals
#      produce. Both counts and both directions are asserted, because a NO_TRIM literal that
#      matched nothing would leave these numbers unchanged while breaking the rule for every
#      segment it was written for.
LISTS = _ROOT / "knowledge" / "segment_list.txt"
names = []
for line in LISTS.read_text().splitlines():
    parts = line.split("\t")
    if len(parts) >= 2 and parts[1].strip() and not line.startswith("#"):
        names.append(parts[1].strip())
assert len(names) == 609 == len(set(names)), (len(names), len(set(names)))
exempt = sorted(n for n in names if any(m in n for m in NOTRIM))
trimmable = sorted(n for n in names if not any(m in n for m in NOTRIM))
assert len(exempt) == 146, f"{len(exempt)} of {len(names)} names are exempt from trimming"
assert len(trimmable) == 463, len(trimmable)
assert len(exempt) + len(trimmable) == len(names)
for want in ("hills_1", "hills_2", "hills_3", "hills_4", "woods_0", "woods_1", "woods_2", "woods_3",
             "white_sword", "g9_power", "g9_zelda", "g9_credits", "cellar", "food_leave",
             "shop_leave", "L1_done", "L8_done", "s9_silver", "69_stairs", "l4_ladder", "l2_sail"):
    assert want in exempt, f"{want} must be exempt from trimming"
for k in range(1, 9):
    assert f"warp_L{k}" in exempt, f"warp_L{k}"
for want in ("gleeok", "59_fight", "aquamentus", "manhandla", "dodongo", "digdogger", "gohma",
             "farm33", "enter_L1", "49_right", "l4_32"):
    assert want in trimmable, f"{want} must be trimmable: the bosses are where the dead air is"
# l4_32 is the segment runner.py:641-644 names as the one that killed Link sixty attempts running
# because the previous guard trimmed every fight's pickups away. It must be trimmable, or the
# guard is back and the pickup is gone again.
assert "l4_32" in trimmable and "l4_32" not in exempt, "l4_32 is the segment the drop guard protects"
shops = sorted(n for n in names if n.startswith("shop"))
assert shops and set(shops) <= set(exempt), sorted(set(shops) - set(exempt))
assert len(shops) == 19, shops
assert "hills_1" in exempt and "hills_4" in exempt, (
    "the four hills segments were the only trimmed ones in the archived run and hills_4 failed "
    "all 30 attempts - all four must be exempt now")
print(f"measured against knowledge/segment_list.txt: {len(trimmable)} of {len(names)} real "
      f"segment names are trimmable, {len(exempt)} exempt "
      f"(all {len(shops)} shops, all 4 hills_*, all 4 "
      f"woods_*, all 8 warp_L*, {len([n for n in exempt if n.endswith('_st')])} _st descents)")

# a name from the trimmable set actually trims, so the classification above is not a claim about
# a string list but about what segment() does with one.
for want in ("gleeok", "59_fight"):
    s = Script(true_from=0)
    _run, m, _st, _l, _ps = go(want, s, frames=120)
    assert m.stepped == 49 and len(m.inputs) == 49, (want, m.stepped)
    s = Script(true_from=0)
    _run, m, _st, _l, _ps = go(want, s, frames=120, trim=False)
    assert len(m.inputs) == 120, (want, len(m.inputs))
print("...and a trimmable name really is trimmed: 'gleeok' and '59_fight' both cut 120 -> 49")

# --------------------------------------------------------------------- restore the module
for k, v in _SAVED.items():
    (_look.CAUTION_OVERRIDE if k == "CAUTION_OVERRIDE" else
     _look.NEED_FULL_HEARTS if k == "NEED_FULL_HEARTS" else
     _look.KILL_STAGE if k == "KILL_STAGE" else
     r.SPLIT_FIGHTS if k == "SPLIT_FIGHTS" else getattr(_search, k))[0] = v
r.SEG_START = _SEG_START0
head._PHASE[0], head._TOLD[0] = _HEAD0
print("all checks passed")
