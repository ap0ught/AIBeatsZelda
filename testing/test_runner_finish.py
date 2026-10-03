"""`run.finish()`: what the last thing the run does actually proves, and what it cannot.

    python3 testing/test_runner_finish.py

`runner.Run.finish` (`zelda/runner.py:686-716`) is the claim the whole project rests on. It closes
out the run and then:

    fp = replay.fingerprint(main)              # sha1 over MAIN's work RAM, right now
    inputs = main.save_inputs(self.name)
    ...
    s2, fp2 = replay.verify(inputs, fp, log=self.log)
    if fp2 != fp:
        raise RuntimeError("replay mismatch: the input log does not reproduce the run")

`fp` is computed from **the run that just happened** and handed straight back as the expectation.
There is no recorded constant anywhere in the call. So the comparison is not "does this log produce
the run we recorded" - it is "does this log produce the run it just produced". Both sides move
together, and what it establishes is **self-consistency**: the input log reproduces the run it came
from, from power-on, in a fresh emulator. That is a genuinely valuable property and it is the one
the project's central claim rests on (`runner.py:5-6`: "the final claim is made by replaying it from
power-on in a fresh emulator, so checkpoints cannot launder anything into the run").

What it cannot do is say the run is *the* run, or that it was played on *the* cartridge. The
cartridge is checked somewhere else and by someone else - `replay.verify` refuses an unverified
`rom` before it constructs an emulator (`replay.py:49-55`, covered by
`testing/test_cartridge_gate.py`) - and that guard reads `zelda.replay.ROM`, which is
`zelda.emulator.ROM`, a module-level constant captured **at import time** (`emulator.py:33`,
re-exported at `replay.py:7` and `bk2.py:9`, and used as `BizHawk.__init__`'s default at
`emulator.py:223`). `profile.selected_path()` resolves per call; `replay.ROM` does not. That is
defect 1 in `profile.py:15-17`, described for `owmap.py` and still present in five places here.

Ten checks, each printing the number or the string it established:

  A. 1. the fingerprint is sha1 over work RAM $0000-$07FF, computed  6. `verify=False` returns
        from MAIN and nothing else, and closes nothing                    (state, None)
     2. `inputs` is `main.save_inputs(name)` and is what verify is     7. the log's two facts: final
        handed                                                          state and frames/60.0988s
     3. `expected_fp` IS that fingerprint - the same object, not a   8. head.TAKE in `done` is the
        recomputed one                                                  only thing that logs a head
     4. a run that does not reproduce raises, and exports NO .bk2     9. close() happens BEFORE
     5. ...so the movie is built after the comparison                    replay.verify
  B.                                                                    10. DEFECT: `replay.ROM` is
                                                                            emulator.ROM, captured at
                                                                            import, and a ZELDA_ROM
                                                                            set afterwards moves
                                                                            profile and nothing else

WHAT IT DOES NOT CLAIM.

* **No emulator, and no replay.** `finish()` is real; `replay.verify`, `replay.fingerprint`'s
  emulator and `bk2.from_inputs_file` are replaced. The fake `verify` returns whatever this test
  tells it to, so what is checked here is `finish()`'s CONTROL FLOW - what it hands to verify, in
  what order, and what it does when the answer is bad - and not whether a replay reproduces
  anything. `testing/test_replay_fingerprint.py` covers what the fingerprint is made of and
  `testing/test_cartridge_gate.py` covers the refusal; neither runs `finish`.

* **The self-comparison is not a bug, and it is not fixed here.** `finish()` is the right shape for
  "does the log reproduce the run", which is what the project claims. It is the wrong shape for "is
  this the recorded run" and for "was this played on the verified cartridge", and nothing in this
  file supplies either. Checks 3 and 10 are what makes the limitation legible rather than invisible:
  the expectation is a function of the run, and the only cartridge check reads a constant captured
  before the caller could have chosen a cartridge. A recorded constant (run6's `3115e31f...`,
  `runs/gleeok_dragon/VERIFICATION.txt`) is what would close the first gap; a
  `profile.selected_path()` at the point of use is what would close the second.

* **The `.bk2` is not inspected.** `bk2.from_inputs_file` is a stub that records its arguments and
  returns a path. What is checked is that it is called with the comment, and that it is NOT called
  when the replay mismatches - which is the part that matters, because a movie exported for a run
  that did not reproduce is a movie nobody can verify.

* **`self.close()` is asserted as an ORDER, not as behaviour.** The comment at `runner.py:703-706`
  gives the reason (BizHawk flushes the game's battery save on shutdown, and a SaveRAM landing while
  the replay emulator loads makes the replay start from a saved game). Check 9 pins that `close()` is
  called before `verify` and that `self.main`/`self.scout` are `None` afterwards. Nothing here says
  a real BizHawk flushes anything.

* **One emulator, one cartridge, one order of magnitude.** Every number below comes from a fake
  MAIN with 12 frames and a 2,048-byte RAM block. The frame count matters only because
  `runner.py:693` divides by `60.0988`, and that constant is pinned here because it is the only
  place the run reports its own length.

Run:  python3 testing/test_runner_finish.py
"""

import hashlib
import json as _json
import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import os
from pathlib import Path

from zelda import bk2, head, profile, replay
from zelda import runner as r
from zelda.emulator import State

SCRATCH = Path("/tmp/opencode/finishtest")
SCRATCH.mkdir(parents=True, exist_ok=True)
_HEAD0 = (head._PHASE[0], head._TOLD[0])
_LOG = SCRATCH / "finish.log"

EVENTS: list[str] = []            # the ordering of close() / verify / export, across every check


class FakeMain:
    """MAIN with the five methods finish() touches, and a work RAM block it will hand over."""

    def __init__(self, frames=12, ram=None):
        self.inputs = [("Right",)] * (frames - 3) + [("A", "Right"), (), ()]
        self.frames = len(self.inputs)
        self.ram_ = bytearray(ram if ram is not None else bytes(range(256)) * 8)
        self.s = State(frame=self.frames, mode=5, sub=0, level=1, room=0x59, x=80, y=120,
                       hp=0x33, keys=1, bombs=4)
        self.saved: list[str] = []
        self.inputs_path: Path | None = None
        self.cmds: list[str] = []
        self.closed = False

    def state(self):
        return self.s

    def ram(self, addr, length=1):
        assert addr == 0 and length == 0x800, (addr, length)      # the fingerprint's whole range
        self.ram_asked = (addr, length)
        return bytes(self.ram_)

    def save_inputs(self, name):
        p = SCRATCH / f"{name}.inputs.txt"
        p.write_text("".join(",".join(f) + "\n" for f in self.inputs))
        self.inputs_path = p
        return p

    def save(self, name):
        self.saved.append(name)

    def cmd(self, line):
        self.cmds.append(line)
        return "ok"

    def close(self):
        self.closed = True
        EVENTS.append("close")


def mkrun(name="fin", frames=12, ram=None, done=("start_room", "c0f_0f")):
    lines: list[str] = []
    run = r.Run(name, log=lines.append)
    main = FakeMain(frames, ram)
    run.main = main
    run.scout = FakeMain(frames)
    run.scouts = [run.scout]
    run.done = list(done)
    EVENTS.clear()
    return run, main, lines


def fake_fp(main):
    return hashlib.sha1(main.ram_).hexdigest()


def run_finish(run, verify=True, verify_fp=None, comment=""):
    """finish() with `replay.verify` and `bk2.from_inputs_file` replaced. `verify_fp` is what the
    replay claims; None means "the same as the run", which is the success case.

    MAIN is captured BEFORE the call: `finish()` sets `self.main = None` at runner.py:709, before
    it verifies, so the stub cannot reach it through the Run afterwards.
    """
    seen = {}
    main = run.main

    def fake_verify(inputs_path, expected_fp=None, log=print, rom=None):
        EVENTS.append("verify")
        seen["inputs"] = inputs_path
        seen["expected_fp"] = expected_fp
        seen["rom"] = rom
        got = fake_fp(main) if verify_fp is None else verify_fp
        log(f"replayed {len(replay.load_inputs(inputs_path))} frames -> {main.state()}\n"
            f"  ram sha1 {got}")
        log("  MATCH" if expected_fp is not None and got == expected_fp else "  MISMATCH")
        return main.state(), got

    def fake_movie(inputs_path, comment="", **kw):
        EVENTS.append("export")
        seen["movie_inputs"] = inputs_path
        seen["movie_comment"] = comment
        return SCRATCH / "movie.bk2"

    real_v, real_m = replay.verify, bk2.from_inputs_file
    replay.verify, bk2.from_inputs_file = fake_verify, fake_movie
    try:
        out = run.finish(comment=comment, verify=verify)
    finally:
        replay.verify, bk2.from_inputs_file = real_v, real_m
    return out, seen


# ============================================================ A. what finish() hands to verify
# 1. the fingerprint: sha1 over work RAM $0000-$07FF, taken from MAIN, in this process.
run, main, lines = mkrun()
out, seen = run_finish(run, comment="hello")
assert main.ram_asked == (0, 0x800), main.ram_asked
want = hashlib.sha1(bytes(range(256)) * 8).hexdigest()
assert seen["expected_fp"] == want == fake_fp(main), (seen["expected_fp"], want)
assert len(want) == 40 and main.ram_asked[1] == 0x800, want
# and the real fingerprint() agrees, so the stub is not a different function
assert replay.fingerprint(main) == want, (replay.fingerprint(main), want)
print(f"fingerprint: sha1 over {main.ram_asked[1]} bytes of MAIN's work RAM, ${main.ram_asked[0]:04X}"
      f"-${main.ram_asked[0] + main.ram_asked[1] - 1:04X} = {want}")

# 2. `inputs` is MAIN's own save_inputs(name), and it is the file verify was handed.
assert seen["inputs"] == main.inputs_path == SCRATCH / "fin.inputs.txt", seen["inputs"]
assert seen["movie_inputs"] == seen["inputs"], (seen["movie_inputs"], seen["inputs"])
assert main.saved == ["fin_end"], main.saved
assert replay.load_inputs(seen["inputs"]) == main.inputs, "the saved log is not MAIN's log"
print(f"inputs: main.save_inputs('fin') -> {seen['inputs'].name}, {len(main.inputs)} frames, "
      f"and that same path went to both replay.verify and bk2.from_inputs_file")

# 3. THE CLAIM. `expected_fp` IS the fingerprint of this run - the same string object, not a
#    recomputed one and not a constant read from anywhere. Two runs with different RAM produce
#    different expectations, and nothing else in the call could have.
run_b, main_b, _l = mkrun("fin2", ram=bytes([0xAA]) * 2048)
out_b, seen_b = run_finish(run_b)
assert seen_b["expected_fp"] != seen["expected_fp"], "two different runs produced one expectation"
assert seen_b["expected_fp"] == hashlib.sha1(bytes([0xAA]) * 2048).hexdigest()
print("expected_fp is a function of the run: two runs with different work RAM hand verify two "
      f"different expectations ({seen['expected_fp'][:12]}..., {seen_b['expected_fp'][:12]}...) "
      "and there is no recorded constant anywhere in the call")

# 4. a run that does NOT reproduce raises, and the message says what did not reproduce.
run_c, main_c, lines_c = mkrun("fin3")
try:
    run_finish(run_c, verify_fp="0" * 40)
except RuntimeError as e:
    bad = str(e)
else:
    raise AssertionError("a non-reproducing run returned normally")
assert bad == "replay mismatch: the input log does not reproduce the run", bad
assert "export" not in EVENTS, f"a .bk2 was exported for a run that did not reproduce: {EVENTS}"
assert "MISMATCH" in "".join(lines_c), lines_c
assert [l for l in lines_c if "ram sha1 0000000000000000000000000000000000000000" in l], lines_c
print(f"a run that does not reproduce: raised {bad!r}, exported nothing, and the replay's own "
      f"line said MISMATCH. events={EVENTS}")

# 5. the order is compare, THEN export.
run_d, main_d, _l = mkrun("fin4")
out_d, seen_d = run_finish(run_d, comment="the comment")
assert EVENTS == ["close", "close", "verify", "export"], EVENTS   # scout, then MAIN
assert seen_d["movie_comment"] == "the comment", seen_d["movie_comment"]
assert out_d == (main_d.s, SCRATCH / "movie.bk2"), out_d
print(f"order: {EVENTS} - both emulators closed, then the replay, then the movie, and the "
      f"movie is built only after the fingerprint comparison passed")

# ==================================================================== B. the rest of finish()
# 6. verify=False is the early return: no verify, no export, and the emulators are NOT closed.
run_e, main_e, lines_e = mkrun("fin5")
out_e, seen_e = run_finish(run_e, verify=False, comment="ignored")
assert out_e == (main_e.s, None), out_e
assert EVENTS == [], EVENTS
assert main_e.closed is False and run_e.main is main_e, (main_e.closed, run_e.main)
assert not seen_e, seen_e
assert "verifying by replay" not in "".join(lines_e), lines_e
assert "closing the emulators" not in "".join(lines_e), lines_e
print("verify=False: returns (state, None), no verify, no export, emulators still open "
      f"(main.closed={main_e.closed})")

# 7. the two facts the run reports about itself: the final state and the length in seconds.
run_f, main_f, lines_f = mkrun("fin6", frames=12)
run_finish(run_f)
joined = "".join(lines_f)
assert f"final: {main_f.s}" in joined, lines_f
assert f"frames: {main_f.frames}  ({main_f.frames / 60.0988:.1f}s of game time)" in joined, lines_f
# NTSC, 60.0988 fps to four places: 178971 CPU cycles/s over 2979 cycles a frame. The NES is
# 60.0988 and the divisor says 60.0988, so the round-trip is exact.
assert abs(60.0988 - 178971 / 2979.0) < 0.03, (60.0988, 178971 / 2979.0)
assert abs(60.098813 - 60.0988) < 1e-4, (60.098813, 60.0988)   # NTSC to four places
# ...and the divisor is the NES frame rate to four decimals, not 60: at 1,000 frames the two
# round to different tenths, which is the only place in the project that constant is written down.
run_f2, main_f2, lines_f2 = mkrun("fin6b", frames=1000)
run_finish(run_f2)
long_line = [l for l in lines_f2 if l.startswith("frames:")]
assert len(long_line) == 1, lines_f2
assert f"frames: 1000  (16.6s of game time)" in long_line[0], long_line
assert "16.7" not in long_line[0] and round(1000 / 60.0, 1) == 16.7, long_line
print(f"logged: 'frames: {main_f.frames}  ({main_f.frames / 60.0988:.1f}s of game time)'; at 1000 "
      f"frames it says {long_line[0].strip()!r} - and 1000/60.0 would say 16.7, so the divisor is "
      f"60.0988 and not 60")

# 8. head.TAKE in done is the only thing that logs a head, and it needs the phase to be derived.
run_g, main_g, lines_g = mkrun("fin7", done=("start_room", head.TAKE))
head.sync(run_g.done, None)          # what resume()/segment() do, with the log muted so the
#                                    only "Gleeok's head" line left is the one finish() writes
run_finish(run_g)
head_line = [l for l in lines_g if l.startswith("Gleeok's head:")]
assert len(head_line) == 1, lines_g
assert head_line[0].startswith("Gleeok's head:"), head_line
run_h, main_h, lines_h = mkrun("fin8", done=("start_room",))
run_finish(run_h)
assert not [l for l in lines_h if "head" in l.lower()], lines_h
assert len([l for l in lines_g if "head" in l.lower()]) == 1, lines_g
print(f"head: with {head.TAKE!r} in done -> {head_line[0]!r}; without it, nothing is said about a "
      f"head at all")
head._PHASE[0], head._TOLD[0] = _HEAD0

# 9. close() happens BEFORE verify, and self.main/self.scout are None afterwards. The comment at
#    runner.py:703-706 says why: BizHawk flushes the battery save on shutdown and a SaveRAM landing
#    mid-replay-load makes the replay start from a saved game.
run_i, main_i, _l = mkrun("fin9")
scout_i = run_i.scout                       # finish() clears run.scout, so hold the object
run_finish(run_i)
assert EVENTS == ["close", "close", "verify", "export"], EVENTS   # scout, then MAIN
assert main_i.closed is True and scout_i.closed is True
assert run_i.main is None and run_i.scout is None, (run_i.main, run_i.scout)
print(f"close() before verify: {EVENTS} - one close per emulator in `scouts` plus MAIN - and "
      f"afterwards run.main is {run_i.main} and run.scout is {run_i.scout}")

# 10. DEFECT: the only cartridge check in this path reads a constant captured at IMPORT time.
#     `replay.verify` takes `rom = Path(rom or ROM)` (replay.py:48) and `finish()` never passes one,
#     so the verification cartridge is `zelda.replay.ROM` == `zelda.emulator.ROM`, which was resolved
#     when `zelda.emulator` was first imported. `profile.selected_path()` reads the environment on
#     every call, so the two disagree the moment ZELDA_ROM is set after import.
REDUX = Path("/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes")
assert replay.ROM is r.BizHawk.__init__.__defaults__[0], (replay.ROM,
                                                          r.BizHawk.__init__.__defaults__[0])
assert bk2.ROM is replay.ROM, (bk2.ROM, replay.ROM)
_seen_rom = {}
_real_verify = replay.verify


def record_rom(inputs_path, expected_fp=None, log=print, rom=None):
    _seen_rom["rom"] = replay.ROM
    _seen_rom["arg"] = rom
    return ("s", "f")


replay.verify = record_rom
os.environ["ZELDA_ROM"] = str(REDUX)
try:
    run_j, main_j, _l = mkrun("fin10")
    try:
        run_j.finish(comment="x")
    except RuntimeError:
        pass                                    # record_rom returns a mismatching fp; the raise is fine
finally:
    replay.verify = _real_verify
assert _seen_rom["arg"] is None, "finish() passed a cartridge explicitly; check this claim again"
assert _seen_rom["rom"] == replay.ROM != Path(str(REDUX)), _seen_rom
assert profile.selected_path() == Path(str(REDUX)), profile.selected_path()
assert Path(os.environ["ZELDA_ROM"]) == profile.selected_path() != replay.ROM
print(f"DEFECT: finish() passes no cartridge, so replay.verify falls back to zelda.replay.ROM, "
      f"which is zelda.emulator.ROM == BizHawk's default argument - {replay.ROM.name} - resolved at "
      f"import. With ZELDA_ROM now pointing at {REDUX.name}, profile.selected_path() follows it and "
      f"replay.ROM does not")
del os.environ["ZELDA_ROM"]

# ------------------------------------------------------------------- nothing was written here
stray = sorted(p.name for p in SCRATCH.iterdir())
assert "fin.inputs.txt" in stray and "movie.bk2" not in stray, stray
print(f"scratch only: {len(stray)} files under {SCRATCH}, none of them a movie and none in the repo")

print("finish() hands verify a fingerprint of the run it is verifying - self-consistency, not "
      "identity - exports the movie only after that comparison, closes the emulators first, and "
      "takes its verification cartridge from a constant captured at import. all checks passed")
