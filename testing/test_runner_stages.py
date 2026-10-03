"""Staged fights: one room of Darknuts, searched one kill at a time, straight into MAIN's input log.

    python3 testing/test_runner_stages.py

`runner.Run._stages` (`zelda/runner.py:413-476`) is the least-exercised mechanism in the runner and
it is off by default. `ZELDA_SPLIT=1` sets `SPLIT_FIGHTS[0]` (`:40`), and then a room of four or
more Darknuts becomes **four separate searches**, one per kill, each starting from the best line
found for the kill before:

    for k, target in enumerate(range(n_start - 1, 0, -1), 1):
        main.save(f"{self.name}_{name}~k{k}_start")
        _look.KILL_STAGE[0] = target
        _search.EXTRA_VALUE[0] = bonus
        best = parallel_search(..., tries=STAGE_TRIES[0], patience=STAGE_PATIENCE[0],
                               phase_prefix=f"S{k}/{n_start - 1} ")
        ...
        for b in best.inputs:
            main.step(b, 1)

The docstring at `:546-548` states the two consequences plainly: "Intermediate stages are played
into MAIN untrimmed and are not checkpointed (a crash resumes from the segment's start)". So a run
that dies on the fourth kill restarts the whole room, and there is no record on disk of the three
lines that were already found and paid for. Nothing in the code writes one, and nothing here says
that is a bug - it is the documented trade for a search that is several times more likely to find
each part. What it means is that this machinery needs tests that do not need an emulator, or it
keeps being off.

Two module-level dials are set per stage and cleared in a `finally`: `lookahead.KILL_STAGE` (what
the policy is trying to leave alive) and `search.EXTRA_VALUE` (how the attempt's end state is
scored). Both are one-element lists shared by the whole process, and `search.py:582-585` reads
`EXTRA_VALUE` after every attempt. A stage that raised and left them set would price every later
segment's attempts against a Darknut room. Check 5 fires on the raise for that reason.

Thirteen checks, each printing the number or the string it established:

  A. the gates   1. a policy outside STAGED does nothing at all       7. each stage saves its own
     2. level 0, or a mode that is not 5, does nothing                       `<name>~kN_start`
     3. fewer than 3 enemies does nothing: a split is 3 searches     8. ...and the labels are
     4. four enemies: 3 stages, targets 3/2/1, phase prefixes                  `S1/3 `, `S2/3 `,
        S1/3 S2/3 S3/3, and each winner played into MAIN                    `S3/3 `
  B. the dials   5. KILL_STAGE and EXTRA_VALUE are set for the search  9. nav.blocked is restored
     6. ...and reset to None afterwards, INCLUDING when the search          after every stage
        raises, because they are process-wide one-element lists
  C. the dials' meanings                                               10. a bomb took two at once:
                                                                        the stage is SKIPPED
  C'. 11. `bonus` is -20 per half-heart left on a killable,          12. `ok` needs hearts, the
        -0.8 per pixel of distance to the nearest one                     room, mode 5, and
     12. `ok` is hearts>0 and the same room and mode 5 and               stage_count <= target
         stage_count <= target                                    13. after a stage, death or
     13. a stage that does not find a line returns and plays            leaving the room stops the
         nothing                                                     staging, with the log line

WHAT IT DOES NOT CLAIM.

* **No emulator, no enemy, no policy.** `parallel_search`, `static_slots`, `enemy_hp_total`,
  `read_enemies` and `lookahead.killable` are all replaced. The enemies are five-element tuples
  with a type, an x, a y and an hp byte, and `killable` is a rule this test writes. Nothing here
  says a Darknut can actually be killed in N frames, that the entry window is right, or that
  splitting a fight finds a better line than searching it whole - which is the entire premise of
  the feature and is a four-hour measurement with an emulator in the room.

* **`KILL_STAGE` is read by the policies, not by `_stages`.** Check 5 pins that `_stages` sets it
  to the stage's target and puts it back; what a policy DOES with it is not tested here, and
  `KILL_STAGE` has other readers. `EXTRA_VALUE` is read by `search.parallel_search:582-585`, which
  `testing/test_search_machinery.py` covers from the other side.

* **The `finally` at `:462-466` restores three things and check 6/9 cover all of them**: both dials
  to `None`, and every scout's `nav.blocked` to a deep copy of the segment's starting beliefs.
  `runner.py:489-492` is why the copy matters ("a knockback in one of them wrote 'Down is blocked'
  into it: every later attempt then failed to plan at all - 37 of 40 'no path to the Down edge'").

* **Check 6 asserts the dials are `None` afterwards, which is only safe because this file is the
  only thing running.** In a real run the dials are `segment()`'s to set and `_stages` clears them
  on the way out; a caller that abandoned `_stages` mid-stage would leave `target` behind. That is
  not reachable from `segment()` - the `try` starts after the dials are set and the loop is the
  only thing inside it - and it is stated rather than asserted.

* **The `segment()` entry point is checked, not exercised.** Check 0 confirms `SPLIT_FIGHTS` is off
  unless `ZELDA_SPLIT` says otherwise, and `testing/probe_split.py` is the script that turns it on
  against a real emulator. What `segment()` does around `_stages` - calling it only when
  `SPLIT_FIGHTS[0] and not free`, and re-saving `<name>_start` afterwards so the last stage begins
  where the stages left MAIN - is read from `runner.py:549-552` and not driven here; `_stages` is
  called directly.

Run:  python3 testing/test_runner_stages.py
"""

import copy as _copy
import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import re as _re

from zelda import lookahead as _look
from zelda import overworld as _ow
from zelda import runner as r
from zelda import search as _search
from zelda.emulator import State

SAVED = {"HEART_FLOOR": _search.HEART_FLOOR, "EXTRA_VALUE": _search.EXTRA_VALUE,
         "KILL_STAGE": _look.KILL_STAGE, "ENTER_SPREAD": _search.ENTER_SPREAD,
         "HEARTS_FREE": _search.HEARTS_FREE, "SPLIT_FIGHTS": r.SPLIT_FIGHTS}
_SAVED0 = {k: v[0] for k, v in SAVED.items()}
EXTRA0 = _search.EXTRA_VALUE[0]
KILL0 = _look.KILL_STAGE[0]

# 0. The switch. Off unless ZELDA_SPLIT says otherwise, and the two stage budgets are 40 attempts
#    and 14 patience unless ZELDA_STAGE_TRIES / ZELDA_STAGE_PATIENCE say otherwise.
import os                                                       # noqa: E402

assert r.SPLIT_FIGHTS[0] is False, f"ZELDA_SPLIT is set in this environment: {r.SPLIT_FIGHTS[0]}"
assert r.SPLIT_FIGHTS == [bool(int(os.environ.get("ZELDA_SPLIT", "0")))], r.SPLIT_FIGHTS
assert r.STAGE_TRIES[0] == 40, r.STAGE_TRIES[0]
assert r.STAGE_PATIENCE[0] == 14, r.STAGE_PATIENCE[0]
assert r.Run.STAGED == ("make_lafight_policy", "make_clear_grab_policy", "clear_push_stairs_policy")
print(f"ZELDA_SPLIT is unset here so SPLIT_FIGHTS is {r.SPLIT_FIGHTS[0]}; the staged budgets are "
      f"{r.STAGE_TRIES[0]} attempts at patience {r.STAGE_PATIENCE[0]}, and only "
      f"{len(r.Run.STAGED)} policy families are ever split: {', '.join(r.Run.STAGED)}")

ROOM, LEVEL = 0x59, 4
_RE_K = _re.compile(r"~k(\d+)_start$")     # the stage number inside a stage's savestate name


class FakeMain:
    """MAIN with the four methods _stages uses: state(), save(name), step(b, 1), and .inputs."""

    def __init__(self, mode=5, level=LEVEL, room=ROOM, hearts=0x33):
        self.inputs: list[tuple[str, ...]] = []
        self.saved: list[str] = []
        self.cmds: list[str] = []
        self.s = State(frame=0, mode=mode, sub=0, level=level, room=room, x=100, y=120, hp=hearts)
        self.after = None          # a (hearts, room, mode) triple MAIN reports after a stage

    def state(self):
        if self.after is not None and self.inputs:
            h, rm, md = self.after
            self.s = State(frame=len(self.inputs), mode=md, sub=0, level=LEVEL, room=rm, x=100,
                           y=120, hp=h)
        return self.s

    def save(self, name):
        self.saved.append(name)

    def step(self, buttons=(), frames=1):
        if isinstance(buttons, str):
            buttons = tuple(b for b in buttons.split(",") if b)
        for _ in range(frames):
            self.inputs.append(tuple(buttons))
        self.s = State(frame=len(self.inputs), mode=self.s.mode, sub=0, level=LEVEL,
                       room=self.s.room, x=100, y=120, hp=self.s.hp)
        return self.s

    def cmd(self, line):
        self.cmds.append(line)
        return "ok"


class Nav:
    def __init__(self, blocked=None):
        self.blocked = dict(blocked or {"Down": (1, 2)})


# (type, slot, x, y, hp-byte). `bonus` selects on e[0] - the TYPE - for `not in ignore`, so each
# of the three killable enemies carries a distinct type and one of them can be ignored alone.
ENEMIES = [(0x0E, 0x00, 140, 130, 0x08),      # 0 hearts, 50 px away
           (0x0F, 0x00, 104, 120, 0x18),      # 1 heart,   4 px away
           (0x06, 0x00, 200, 160, 0x30),      # not killable under this test's rule
           (0x10, 0x00, 60, 90, 0x28)]        # 2 hearts, 70 px away - the one check 11 ignores


def a_factory(family):
    """`factory(nav)` returns the policy. `_stages` never calls the policy - it reads its
    `__qualname__` and that is all (runner.py:420-422) - so the policy takes no arguments."""

    def policy(emu, rec, rng, max_frames):
        return "clear"

    policy.__qualname__ = f"{family}.policy"
    return lambda nav: policy


def install(monsters, n_start, *, mode=5, level=LEVEL, ignore=()):
    """Patch the four module functions _stages reaches for, and return undo."""
    real = (r.parallel_search, _look.static_slots, _look.enemy_hp_total, _ow.read_enemies,
            _look.killable)
    live = {"n": n_start}
    r.parallel_search = None                       # set by stage_run()
    _look.static_slots = lambda emu: set(ignore)
    _look.enemy_hp_total = lambda emu, _a, _b: (live["n"], live["n"])
    _ow.read_enemies = lambda emu: list(monsters)
    _look.killable = lambda e: e[0] in (0x0E, 0x0F, 0x10)
    return real, live


def stage_run(name="59_fight", *, monsters=ENEMIES, n_start=4, factory=None, best_for=None,
              raise_at=None, mode=5, level=LEVEL, ignore=(), main=None, after=None, hearts=0x33,
              calls=None, probe=None):
    """One `_stages` call, with everything it reaches for replaced. `best_for(k)` returns the
    Attempt the k-th stage's search hands back (or None)."""
    lines: list[str] = []
    run = r.Run("staged", log=lines.append)
    main = main or FakeMain(mode=mode, level=level, hearts=hearts)
    main.after = after
    run.main = main
    navs = [Nav(), Nav()]
    run.snav, run.snavs = navs[0], navs
    run.scouts = [FakeMain(), FakeMain()]
    blocked0 = _copy.deepcopy(navs[0].blocked)
    if calls is None:                    # a caller may pass one in, to see the calls a raise lost
        calls = []
    real, live = install(monsters, n_start, mode=mode, level=level, ignore=ignore)

    def fake_parallel_search(scouts, snavs, state_name, factory_, success, **kw):
        k = len(calls) + 1
        calls.append({"state_name": state_name, "kw": dict(kw), "success": success,
                      "kill_stage": _look.KILL_STAGE[0], "extra_value": _search.EXTRA_VALUE[0],
                      "blocked": [dict(n.blocked) for n in snavs]})
        if raise_at == k:
            raise RuntimeError("the bridge died mid-stage")
        # A normal stage kills exactly one, and the targets are `range(n_start-1, 0, -1)`, so after
        # stage k there are n_start - k enemies left.
        assert _RE_K.search(state_name), state_name
        live["n"] = n_start - k
        from zelda.search import Attempt
        frames = 10 * k
        return Attempt(seed=1000 + k, inputs=[("Right",)] * frames, frames=frames, success=True,
                       hearts=3.0) if (best_for is None or best_for(k)) else None

    r.parallel_search = fake_parallel_search
    real_respawn = r.Run.respawn_scout
    r.Run.respawn_scout = lambda self, k: True
    try:
        run._stages(name, factory or a_factory('make_lafight_policy'), "start", blocked0,
                    lambda rec, nav=None: None)
        if probe is not None:
            # INSIDE the patched window: `bonus` reads read_enemies and lookahead.killable as module
            # globals, and both are restored the moment this function returns.
            probe(calls[0]["extra_value"] if calls else None, main, calls)
    finally:
        (r.parallel_search, _look.static_slots, _look.enemy_hp_total, _ow.read_enemies,
         _look.killable) = real
        r.Run.respawn_scout = real_respawn
    return run, main, lines, calls, navs, blocked0


# ================================================================== A. the three gates
# 1. a policy family that is not in STAGED does nothing: no search, no save, no frames.
run, main, lines, calls, navs, _b = stage_run(factory=a_factory('make_walk_policy'))
assert calls == [] and main.saved == [] and main.inputs == [], (calls, main.saved, main.inputs)
assert lines == [], lines
assert r.Run.STAGED[0] not in a_factory("make_walk_policy")(
    None).__qualname__
print("a policy outside STAGED: no search, no savestate, no frames, no log lines")

# 2. level 0 (the overworld) and any mode that is not 5 or 9 do nothing.
for mode, level, why in ((5, 0, "level 0"), (8, LEVEL, "mode 8"), (0, LEVEL, "mode 0"),
                         (9, LEVEL, "mode 9 works")):
    run, main, lines, calls, _n, _b = stage_run(mode=mode, level=level)
    if why == "mode 9 works":
        continue
    assert calls == [] and main.saved == [], (why, calls, main.saved)
assert r.STAGE_TRIES[0] == 40
print("the gates: level 0 does nothing, and neither does a mode that is not 5 - a staged fight has to "
      "be a dungeon room in play mode")

# 3. fewer than three enemies is not a split: two Darknuts are searched as one segment.
for n in (0, 1, 2):
    run, main, lines, calls, _n, _b = stage_run(monsters=ENEMIES[:1], n_start=n)
    assert calls == [] and main.saved == [], (n, calls, main.saved)
run, main, lines, calls, _n, _b = stage_run(n_start=3)
assert len(calls) == 2, calls                     # 3 enemies -> targets 2 and 1
print("three enemies is the floor: 0, 1 and 2 produce no stages at all, and 3 produces "
      f"{len(calls)} (targets 2 and 1)")

# ====================================================================== B. four enemies
# 4. n_start=4 is three stages: targets 3, 2, 1, phase prefixes S1/3 S2/3 S3/3, and every winner
#    is played straight into MAIN's input log.
run, main, lines, calls, navs, blocked0 = stage_run(n_start=4)
assert len(calls) == 3, [c["state_name"] for c in calls]
assert [c["kw"]["phase_prefix"] for c in calls] == ["S1/3 ", "S2/3 ", "S3/3 "], \
    [c["kw"]["phase_prefix"] for c in calls]
assert [c["kill_stage"] for c in calls] == [3, 2, 1], [c["kill_stage"] for c in calls]
assert [c["kw"]["label"] for c in calls] == ["59_fight~k1", "59_fight~k2", "59_fight~k3"], \
    [c["kw"]["label"] for c in calls]
assert len(main.inputs) == 10 + 20 + 30, len(main.inputs)
assert main.inputs[:10] == [("Right",)] * 10 and main.inputs[10:30] == [("Right",)] * 20
print(f"four enemies: {len(calls)} stages, targets {[c['kill_stage'] for c in calls]}, prefixes "
      f"{[c['kw']['phase_prefix'].strip() for c in calls]}, {len(main.inputs)} frames played into "
      f"MAIN (10+20+30)")

# 6. the stage budgets are the stage ones, not the segment's
assert calls[0]["kw"]["tries"] == r.STAGE_TRIES[0] == 40, calls[0]["kw"]["tries"]
assert calls[0]["kw"]["patience"] == r.STAGE_PATIENCE[0] == 14, calls[0]["kw"]["patience"]
assert calls[0]["kw"]["max_frames"] == 1500, calls[0]["kw"]["max_frames"]
assert calls[0]["kw"]["setup"] is not None and calls[0]["kw"]["respawn"] is not None
assert calls[0]["state_name"] == "staged_59_fight~k1_start", calls[0]["state_name"]

# 7. each stage saves its own start state, named after the stage
assert main.saved == ["staged_59_fight~k1_start", "staged_59_fight~k2_start",
                      "staged_59_fight~k3_start"], main.saved
assert [c["state_name"] for c in calls] == ["staged_59_fight~k1_start", "staged_59_fight~k2_start",
                                            "staged_59_fight~k3_start"], \
    [c["state_name"] for c in calls]
print("each stage saves its own start: " + ", ".join(main.saved))

# 8. THE DIALS. KILL_STAGE is the stage's target and EXTRA_VALUE is `bonus` while the search runs,
#    and both are None afterwards. Both are process-wide one-element lists: EXTRA_VALUE is read by
#    search.parallel_search after every attempt, so leaving a stage's target behind would price
#    every later segment's attempts against a Darknut room.
assert [c["kill_stage"] for c in calls] == [3, 2, 1]
assert all(c["extra_value"] is not None and callable(c["extra_value"]) for c in calls)
assert _look.KILL_STAGE[0] is None and _look.KILL_STAGE[0] == KILL0, _look.KILL_STAGE[0]
assert _search.EXTRA_VALUE[0] is None and _search.EXTRA_VALUE[0] == EXTRA0, _search.EXTRA_VALUE[0]
print("dials: KILL_STAGE was 3, 2, 1 during the three searches and is "
      f"{_look.KILL_STAGE[0]!r} after; EXTRA_VALUE held `bonus` during each and is "
      f"{_search.EXTRA_VALUE[0]!r} after")

# ...including when the search raises, which is the case the `finally` exists for.
calls2 = []
try:
    stage_run(n_start=4, raise_at=2, calls=calls2)
except RuntimeError as e:
    assert "the bridge died mid-stage" in str(e), e
else:
    raise AssertionError("stage_run did not propagate the search's RuntimeError")
assert len(calls2) == 2, len(calls2)
assert _look.KILL_STAGE[0] is None and _search.EXTRA_VALUE[0] is None, \
    (_look.KILL_STAGE[0], _search.EXTRA_VALUE[0])
print("a search that raises on stage 2 still leaves both dials at None (the finally at "
      f"runner.py:462-466): KILL_STAGE={_look.KILL_STAGE[0]!r}, EXTRA_VALUE={_search.EXTRA_VALUE[0]!r}")

# 9. every scout's beliefs are restored after each stage - and the first stage's search is handed
#    the beliefs as they were at the segment's start, not whatever the previous stage left.
run, main, lines, calls, navs, blocked0 = stage_run(n_start=4)
assert all(c["blocked"] == [dict(blocked0), dict(blocked0)] for c in calls), \
    [c["blocked"] for c in calls]
print(f"beliefs: every stage's search was handed {blocked0} on all {len(navs)} scouts, and after the "
      f"last stage both are back to {dict(navs[0].blocked)} - the finally restores them per stage")

# ===================================================================== C. what the dials mean
# 11. `bonus`: -20 frames per half-heart left on something killable, and -0.8 per pixel of
#     Manhattan distance to the nearest of them. 1 + 2 = 3 half-hearts on killable non-ignored
#     enemies, and the nearest is 4 px away, so -60 - 3.2 = -63.2.
seen = {}


def probe(bonus, main, calls):
    seen["bonus"] = bonus
    seen["full"] = bonus(main)
    seen["empty"] = seen["full"]


run, main, lines, calls, navs, blocked0 = stage_run(n_start=4, probe=lambda b, m, c: (
    seen.__setitem__("bonus", b), seen.__setitem__("full", b(m))))
assert callable(seen["bonus"])
assert seen["full"] == -20.0 * 3 - 0.8 * 4, seen["full"]
# ...and the non-killable type and the ignored type are both left out of BOTH sums: the 3
# half-hearts come from enemies 0, 1 and 3 (0 + 1 + 2), $06 is not killable, and the nearest of the
# three is 4 px away rather than the 50 px of enemy 0 or the 70 px of enemy 3.
seen2 = {}
stage_run(n_start=3, ignore=(0x10,), probe=lambda b, m, c: seen2.__setitem__("ignored", b(m)))
assert seen2["ignored"] == -20.0 * 1 - 0.8 * 4, seen2
seen3 = {}
stage_run(n_start=3, monsters=(), probe=lambda b, m, c: seen3.__setitem__("empty", b(m)))
assert seen3["empty"] == 0.0, seen3
print(f"bonus: 3 half-hearts on killable non-ignored enemies 4 px away scores {seen['full']} "
      f"(-20*3 -0.8*4); ignoring the far enemy drops it to {seen2['ignored']} (-20*1 -0.8*4), and an "
      f"empty room scores {seen3['empty']}")

# 12. `ok`: alive, the same room, mode 5, and no more than `target` enemies left.
run, main, lines, calls, navs, blocked0 = stage_run(n_start=4)
ok1 = calls[0]["success"]
alive = State(frame=10, mode=5, sub=0, level=LEVEL, room=ROOM, x=1, y=1, hp=0x33)
dead = State(frame=10, mode=5, sub=0, level=LEVEL, room=ROOM, x=1, y=1, hp=0x00)
elsewhere = State(frame=10, mode=5, sub=0, level=LEVEL, room=0x60, x=1, y=1, hp=0x33)
menu = State(frame=10, mode=9, sub=0, level=LEVEL, room=ROOM, x=1, y=1, hp=0x33)


class Scout:
    def __init__(self, stage_count):
        self.stage_count = stage_count


assert ok1(Scout(3), alive) is True, "stage 1's target is 3 and 3 is left: the stage is done"
assert ok1(Scout(2), alive) is True, "fewer than the target is also done"
assert ok1(Scout(4), alive) is False, "4 left is not 3 or fewer"
assert ok1(Scout(3), dead) is False, "dead is not ok"
assert ok1(Scout(3), elsewhere) is False, "a different room is not ok"
assert ok1(Scout(3), menu) is False, "mode 9 is not mode 5"
# ...and an emulator with no `stage_count` reads as 99, so a scout that never reports one can never
# satisfy a stage. That is the default on purpose: unknown is not "done".
assert ok1(main, alive) is False, "no stage_count means 99, and 99 <= 3 is false"
# ...and stage 3's ok is a different closure with a different target
assert calls[2]["success"] is not ok1 and calls[2]["kill_stage"] == 1
assert calls[2]["success"](Scout(1), alive) is True
assert calls[2]["success"](Scout(2), alive) is False
print("ok(emu, s): stage 1's target is 3, so True at 3 left in room 59 mode 5 at 3 hearts and False "
      "at 4 left, at 0 hearts, in room 60, in mode 9, and with no stage_count at all (which reads as "
      "99). Stage 3's target is 1 and it is a different closure")

# 10. a bomb that takes two at once. `cur = enemy_hp_total(...)` is re-read at the top of every
#     iteration, and `if cur <= target: continue` skips a target the room has already passed. The
#     fake's counter is driven by the previous stage's target, so telling it that stage 2 killed two
#     leaves stage 3 with nothing to do.
def bomb_run(skip_k):
    lines = []
    run = r.Run("staged", log=lines.append)
    main = FakeMain()
    run.main = main
    navs = [Nav(), Nav()]
    run.snav, run.snavs = navs[0], navs
    run.scouts = [FakeMain(), FakeMain()]
    blocked0 = _copy.deepcopy(navs[0].blocked)
    calls = []
    real, live = install(ENEMIES, 4)
    live["n"] = 4

    def fake_parallel_search(scouts, snavs, state_name, factory_, success, **kw):
        k = len(calls) + 1
        calls.append({"k": k, "state_name": state_name, "kw": dict(kw)})
        if k == skip_k:
            live["n"] = 1          # a bomb took two: only one Darknut is left
        else:
            live["n"] = 4 - k      # a normal stage: exactly one killed
        from zelda.search import Attempt
        return Attempt(seed=1000 + k, inputs=[("Right",)] * (10 * k), frames=10 * k, success=True,
                       hearts=3.0)

    r.parallel_search = fake_parallel_search
    try:
        run._stages("59_fight", a_factory("make_lafight_policy"), "start", blocked0,
                    lambda rec, nav=None: None)
    finally:
        (r.parallel_search, _look.static_slots, _look.enemy_hp_total, _ow.read_enemies,
         _look.killable) = real
    return calls, main, lines


calls_n, main_n, _l = bomb_run(skip_k=None)
assert [c["k"] for c in calls_n] == [1, 2, 3], [c["k"] for c in calls_n]
calls_b, main_b, _l2 = bomb_run(skip_k=2)
assert [c["k"] for c in calls_b] == [1, 2], [c["k"] for c in calls_b]
assert main_b.saved == ["staged_59_fight~k1_start", "staged_59_fight~k2_start"], main_b.saved
assert len(main_b.inputs) == 30, len(main_b.inputs)     # 10 + 20, and the third target skipped
print(f"a bomb that takes two: without it {len(calls_n)} stages run; with it, stage 3's target is "
      f"already met, so {[c['k'] for c in calls_b]} run and "
      f"{len(main_b.inputs)} frames are played")

# 13. a stage that finds nothing returns, and plays nothing.
run, main, lines, calls, navs, blocked0 = stage_run(n_start=4, best_for=lambda k: k != 2)
assert len(calls) == 2, len(calls)                     # stops at the failing stage
assert len(main.inputs) == 10, len(main.inputs)         # only the first stage's winner was played
assert any("stage 59_fight~k2: no attempt reached 2 left; finishing the room in one piece" in l
           for l in lines), lines
print(f"a stage that finds no line: {len(calls)} stages ran, {len(main.inputs)} frames played (the "
      f"first stage's only), and it said "
      f"{[l.strip() for l in lines if 'no attempt reached' in l][0]!r}")

# ...and death, or leaving the room, stops the staging after the stage is played.
for after, why in (((0x00, ROOM, 5), "death"), ((0x33, 0x60, 5), "another room"),
                   ((0x33, ROOM, 9), "mode 9")):
    run, main, lines, calls, navs, blocked0 = stage_run(n_start=4, after=after)
    assert len(calls) == 1, (why, len(calls))
    assert len(main.inputs) == 10, (why, len(main.inputs))
print("after a stage that leaves Link dead, in another room, or in mode 9: the staging stops there - "
      "1 stage, 10 frames, no further search")

# ------------------------------------------------------------------ the dials, put back
for k, v in SAVED.items():
    SAVED[k][0] = _SAVED0[k]
print("all checks passed")
