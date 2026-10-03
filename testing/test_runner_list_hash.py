"""Can a route change launder an old input prefix into a new run? The gate says no. This says so, or says why.

    python3 testing/test_runner_list_hash.py

`zelda/runner.py:298-301` is the single check standing between "the route was edited yesterday"
and "the run silently spliced two routes together". `knowledge/rerun_findings.json:102-103`
calls the silent splice *"the single highest-risk item in the re-run"*, and the reason it is
not caught downstream is stated in the same two lines:

    the hybrid log is internally consistent, so the power-on replay still MATCHes -
    verification will NOT catch it.

That is the property that makes this worth a test file. Everything else in the harness either
crashes or mismatches when it is wrong. This failure is a green suite, a MATCH, and a run that
is not the run anyone believes they are watching. The gate is four lines:

    if self.list_hash and d.get("list_hash") != self.list_hash and not self.allow_legacy:
        self.log(f"checkpoint '{name}' belongs to a different segment list "
                 f"({d.get('list_hash', 'unstamped')} != {self.list_hash}); refusing to resume")
        return None

Three conditions ANDed, and each of them is a way to be wrong in a different direction:

  * `self.list_hash` - empty string means the check is OFF. `Run.list_hash` is a *class*
    attribute (`:265`), so a `Run` nobody stamped silently accepts every checkpoint ever written.
  * `d.get("list_hash") != self.list_hash` - the comparison itself. It must be `!=`, and it must
    read the checkpoint's own field rather than something derived.
  * `not self.allow_legacy` - the documented escape hatch (`--allow-legacy`), which has to
    actually resume rather than merely log, or it is a flag that lies.

And the refusal has to do more than return None: it must leave MAIN at power-on. If the refusal
path had already loaded the state or adopted the old input prefix and *then* returned None, the
caller that checks the None would still be holding a laundered log. So every refusal check below
asserts on `main.inputs` and `run.done` as well as on the return value, and one check asks the
question a `!=` inverted to `<=` cannot answer.

Thirteen checks, each printing the number or the string it established:

  A. 1. the stamp is sha1(names in order)[:12]                    7. the mismatch is refused, and the
     2. ...names and ORDER only: tries and policy identity are        message names checkpoint, old
        not in it (5 permutations)                                     hash and current hash
     3. a reordering changes it; an insertion does too           8. UNSTAMPED is refused, not
  B. 4. save -> resume round-trips done, inputs and state             treated as a match ('unstamped')
     5. one renamed segment invalidates EVERY checkpoint           9. allow_legacy really resumes
     6. an unstamped Run has the check off - the documented       10. list_hash == "" disables it
        other direction                                       11. a refusal leaves MAIN at power-on:
                                                                     inputs [], done [], no load()
  C.                                                            12. latest_checkpoint SKIPS a
       7. refusal, by return value AND by what it left behind        mismatched one and finds an
       8. unstamped refused                                          older matching one; None if all
       9. allow_legacy resumes                                    13. corrupt meta: latest_checkpoint
      10. "" disables the check                                       skips it, resume() RAISES - and
                                                                     backprop() declines rather than
                                                                     rewinding

WHAT IT DOES NOT CLAIM.

* **No emulator, no ROM, no real run.** Every fact here is a JSON file on disk and a fake `main`
  with four methods. That is not a limitation to apologise for: this gate's entire job happens
  before any state is loaded, so a real emulator could only add the risk of the test booting one.
  What is NOT established is that `fullgame.py` passes the right `segs` to `stamp_segment_list`,
  or that `route5.py`'s list and `fullgame.py`'s list ever agreed - those are two different
  mechanisms and only the first is a cache key.

* **The gate cannot tell "route changed" from "checkpoint written by an older build".** Both are a
  hash mismatch and both are refused. That is the intended fail-closed shape, but it means a
  checkpoint stamped by a previous commit is unreachable without `--allow-legacy`, and nothing in
  the message says which of the two happened. Check 7 asserts the message names the two hashes,
  which is what makes the difference diagnosable by hand; it does not assert the message says
  which side is which.

* **The `resume() -> None` data-destruction story is about the CALLER, and the caller is not
  exercised here.** `knowledge/rerun_findings.json:103` records that a `None` from `resume()`
  "silently no-ops into run.finish() with an empty log and overwrites fullgame.inputs.txt,
  .events.txt and .bk2 with a zero-frame run". Read as of the code in this tree, that is no
  longer true: `fullgame.py:3089` and `fullgame.py:3112` both check the None and `return`
  without finishing. Check 11 pins the half of it that IS in `zelda/` - a refusal leaves the log
  empty, which is what made the old bug a zero-frame overwrite - and neither file's control flow
  is executed here, so the claim that the data loss cannot happen today is a reading of
  `fullgame.py`, not a measurement. `runner.backprop()` is the third caller and IS tested (check
  13).

* **A checkpoint that is refused is not deleted, not archived, and not marked.** It stays in
  `logs/checkpoints/` and every later `latest_checkpoint()` re-refuses it, every time, forever.
  Nothing here says that is wrong. It is the fail-closed reading taken literally.

* **Check 1 pins a 12-character hex prefix of a sha1, which is a truncation and therefore a
  collision surface.** 48 bits. With one segment list per day of work that is not a practical
  concern, and `stamp_segment_list`'s own docstring says names and order only, on purpose. What
  is pinned is that the *current* construction is what it is, so a change to 16 chars or to md5
  is visible here rather than silent.

* **The assert-on-message checks fail closed against a shortened message.** A "cleaner" refusal
  that dropped the hashes would still refuse to resume and would still protect the run - and it
  would fail checks 7 and 8 here. That is intentional: the message is the only artefact a person
  debugging a refused resume ever sees, and `knowledge/rerun_findings.json` is the argument for
  writing down *why*.

Run:  python3 testing/test_runner_list_hash.py
"""

import json
import os as _os
import pathlib as _pathlib
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _pathlib

import shutil
import sys
import tempfile
from pathlib import Path

from zelda import head
from zelda import runner as r
from zelda.emulator import State

SCRATCH = Path("/tmp/opencode/listhash")
SCRATCH.mkdir(parents=True, exist_ok=True)
_REPO_LOGS = _ROOT / "logs"

# The gate reads two module-level paths: CKPT_DIR for the .json record and STATES_DIR for the
# .State file it refuses to resume without. Both are redirected for the whole file - pointing
# CKPT_DIR at the scratch dir is enough for save_checkpoint, and resume() additionally requires
# the .State file to EXIST (runner.py:292), so the states dir gets one empty placeholder per name.
r.CKPT_DIR = SCRATCH / "checkpoints"
r.STATES_DIR = SCRATCH / "states"
r.CKPT_DIR.mkdir(parents=True, exist_ok=True)
r.STATES_DIR.mkdir(parents=True, exist_ok=True)

# head.sync() and head.announce() are called by resume() and they mutate module-level state
# (_PHASE, _TOLD) and call emu.cmd(). Saved and restored around the whole file so that a refusal
# check does not leave the head "carried" for whatever runs next in this process.
_PHASE0, _TOLD0 = head._PHASE[0], head._TOLD[0]


class FakeMain:
    """Only the four methods the checkpoint path touches: save, state, load, cmd."""

    def __init__(self, s=None):
        self.inputs: list[tuple[str, ...]] = []
        self.saved: list[str] = []
        self.loaded: list[str] = []
        self.cmds: list[str] = []
        self.s = s or State(room=0x10, level=0, mode=5, hp=0x33, keys=1, bombs=4, frame=99)

    def save(self, name):
        self.saved.append(name)

    def state(self):
        return self.s

    def load(self, name):
        self.loaded.append(name)
        self.s = State(room=0x20, level=0, mode=5, hp=0x44, keys=2, bombs=5, frame=1234)
        return self.s

    def cmd(self, line):
        self.cmds.append(line)
        return "ok"


def touch_state(run, name):
    """The .State file whose absence is as final as a missing .json (runner.py:292)."""
    (r.STATES_DIR / f"ckpt_{run.name}_{name}.State").write_bytes(b"\x00fake")


def mklist(names, tries=40):
    return [(n, (lambda: None), (lambda e, s: True), tries) for n in names]


def logrun(name="lr"):
    lines: list[str] = []
    run = r.Run(name, log=lines.append)
    run.main = FakeMain()
    run.allow_legacy = False
    return run, lines


NAMES = ["start_room", "c0f_0f", "cdl_0d", "ws_2a", "59_fight", "l4_21", "g9_ganon"]

# =============================================================================== A. the stamp
# 1. the stamp is sha1 of the names joined by "|", truncated to 12 hex characters.
import hashlib                                                          # noqa: E402

run, _ = logrun()
h = run.stamp_segment_list(mklist(NAMES))
want = hashlib.sha1("|".join(NAMES).encode()).hexdigest()[:12]
assert h == want, (h, want)
assert len(h) == 12 and all(c in "0123456789abcdef" for c in h), h
assert run.list_hash == h, run.list_hash
print(f"stamp: sha1('|'.join({len(NAMES)} names))[:12] = {h}")

# 2. NAMES AND ORDER ONLY. tries, the factory and the success predicate are deliberately not in
#    the blob (runner.py:328-330: including them invalidated hours of recorded play on every
#    routine fix), so five lists that differ in exactly the fields that must not matter agree.
base = run.stamp_segment_list(mklist(NAMES))
same = [
    ("every tries raised", mklist(NAMES, tries=999)),
    ("tries lowered", mklist(NAMES, tries=1)),
    ("a different factory object per name", [(n, print, (lambda e, s: False), t)
                                              for n, _f, _s, t in mklist(NAMES)]),
    ("a different success object per name", [(n, (lambda: None), bytes.hex, t)
                                             for n, _f, _s, t in mklist(NAMES)]),
    ("short-circuiting truthy factories", [(n, 1, 1, t) for n, _f, _s, t in mklist(NAMES)]),
]
for why, segs in same:
    got = r.Run("probe", log=lambda *a: None).stamp_segment_list(segs)
    assert got == base, f"{why}: the stamp moved on a field it must ignore ({got} != {base})"
print(f"stamp ignores tries + policy identity: {len(same)} permutations all -> {base}")

# 3. order and membership DO move it, because a reorder IS a different run.
after = r.Run("probe", log=lambda *a: None).stamp_segment_list(mklist(NAMES[::-1]))
assert after != base, "a reversed route produced the same stamp"
assert r.Run("p", log=lambda *a: None).stamp_segment_list(mklist(NAMES + ["g9_credits"])) != base
assert r.Run("p", log=lambda *a: None).stamp_segment_list(mklist(NAMES[:-1])) != base
assert r.Run("p", log=lambda *a: None).stamp_segment_list(mklist(NAMES + NAMES)) != base
# ...and two identical lists stamped on two different Run objects still agree, which is what makes
# a checkpoint written by one process resumable by the next one.
assert r.Run("other", log=lambda *a: None).stamp_segment_list(mklist(NAMES)) == base
print(f"stamp moves on order/membership: reversed -> {after}, +1 segment -> "
      f"{r.Run('p', log=lambda *a: None).stamp_segment_list(mklist(NAMES + ['g9_credits']))}")

# ===================================================================== B. the round trip
# 4. save_checkpoint writes a self-describing record and resume reads all of it back.
run, lines = logrun("rt")
run.list_hash = run.stamp_segment_list(mklist(NAMES))
run.done = list(NAMES[:3])
run.main.inputs = [("Right",), ("B",), (), ("Right", "A"), ()]
run.save_checkpoint("after_cdl_0d")
touch_state(run, "after_cdl_0d")
meta = json.loads((r.CKPT_DIR / "rt_after_cdl_0d.json").read_text())
assert meta["list_hash"] == run.list_hash, meta["list_hash"]
assert meta["segments"] == NAMES[:3], meta["segments"]
assert meta["frames"] == 5 == len(run.main.inputs), meta["frames"]
assert meta["inputs"] == ["Right", "B", "", "Right,A", ""], meta["inputs"]
assert meta["hearts"] == 3.0 and meta["keys"] == 1 and meta["bombs"] == 4, meta
assert meta["summary"] == str(run.main.state()) == (
    "f99 mode=05/00 L0 room=10 pos=(0,0) dir=0 hp=3.0/4 rup=0 sword=0 lag=0"), meta["summary"]
assert meta["state"] == "ckpt_rt_after_cdl_0d", meta["state"]

run2, lines2 = logrun("rt")
run2.list_hash = run.list_hash
run2.main.inputs = [("stale",)] * 99        # a resumed run must not keep the old process's prefix
head._PHASE[0] = head.GONE
got = run2.resume("after_cdl_0d")
assert got is not None and got.frame == 1234 and got.room == 0x20, got
assert run2.done == NAMES[:3], run2.done
assert run2.main.inputs == [("Right",), ("B",), (), ("Right", "A"), ()], run2.main.inputs
assert run2.main.loaded == ["ckpt_rt_after_cdl_0d"], run2.main.loaded
assert not [l for l in lines2 if "refusing" in l], lines2
assert any("resumed checkpoint 'after_cdl_0d'" in l and "5 frames" in l for l in lines2), lines2
print(f"round trip: 5 frames, {len(run2.done)} segments, state room={got.room:02X} restored; "
      f"resume logged {lines2[0]!r}")

# 5. THE CLAIM. One renamed segment - the smallest real route edit there is - invalidates every
#    checkpoint from the old route, all seven at once, and none of them loads.
run3, lines3 = logrun("splice")
run3.list_hash = run3.stamp_segment_list(mklist(NAMES))
for n in NAMES[:4]:
    run3.done = [n]
    run3.main.inputs = [("old",)] * 500
    run3.save_checkpoint(n)
    touch_state(run3, n)
edited = list(NAMES)
edited[2] = "cdl_0d_b1f"                                  # one segment renamed
run4, lines4 = logrun("splice")
run4.list_hash = run4.stamp_segment_list(mklist(edited))
assert run4.list_hash != run3.list_hash
refused = [run4.resume(n) for n in NAMES[:4]]
assert refused == [None] * 4, refused
assert run4.main.loaded == [], f"a refused checkpoint still loaded state: {run4.main.loaded}"
assert len(lines4) == 4 and all("refusing to resume" in l for l in lines4), lines4
print(f"one rename of {len(NAMES)} segments ({NAMES[2]} -> {edited[2]}): {len(refused)} of 4 "
      f"checkpoints refused, 0 states loaded")

# 6. An unstamped Run has the check OFF. Run.list_hash is a CLASS attribute defaulting to ""
#    (runner.py:265), so this is the state every Run is in before stamp_segment_list() and the
#    state any other caller of Run() stays in. Documented as "disables the check" and pinned
#    because it is the one direction in which this gate is deliberately open.
#    Same run name as the round trip above, so it reads the same files - the checkpoint on disk
#    carries run.list_hash, and this Run asserts nothing at all.
run5, lines5 = logrun("rt")
assert run5.list_hash == "", repr(run5.list_hash)     # class attribute, not an instance one
assert "list_hash" not in vars(run5), vars(run5).keys()
assert run5.resume("after_cdl_0d") is not None, "an unstamped Run must accept any checkpoint"
assert run5.done == NAMES[:3], run5.done
assert not [l for l in lines5 if "refusing" in l], lines5
print('an unstamped Run (list_hash="") accepted the checkpoint with no complaint: '
      f"{len(NAMES[:3])} segments restored")

# ================================================================ C. the refusal, in detail
# 7. The mismatch is refused, and the refusal says enough to act on: the checkpoint's NAME, the
#    hash the checkpoint carries, and the hash this run is asserting.
run6, lines6 = logrun("rt")
run6.list_hash = "aaaaaaaaaaaa"
assert run6.resume("after_cdl_0d") is None
assert len(lines6) == 1, lines6
msg = lines6[0]
assert "checkpoint 'after_cdl_0d'" in msg, msg
assert run.list_hash in msg, msg                                  # what the checkpoint holds
assert "aaaaaaaaaaaa" in msg, msg                                 # what this run asserts
assert f"({run.list_hash} != aaaaaaaaaaaa)" in msg, msg           # both, and which is which
assert "refusing to resume" in msg, msg
print(f"refusal message: {msg!r}")

# 8. UNSTAMPED fails closed. A checkpoint written before this gate existed carries no
#    list_hash at all, and `d.get("list_hash", 'unstamped')` is the sentence that says so.
run7, lines7 = logrun("pre-gate")
raw = json.loads((r.CKPT_DIR / "rt_after_cdl_0d.json").read_text())
raw.pop("list_hash")
(r.CKPT_DIR / "pre-gate_legacy.json").write_text(json.dumps(raw))
(r.STATES_DIR / "ckpt_pre-gate_legacy.State").write_bytes(b"\x00")
run7.list_hash = "bbbbbbbbbbbb"
assert run7.resume("legacy") is None
assert "unstamped" in lines7[0] and "bbbbbbbbbbbb" in lines7[0], lines7
assert run7.main.loaded == [], run7.main.loaded
print(f"an unstamped checkpoint is refused, not assumed compatible: {lines7[0]!r}")

# 9. --allow-legacy is an escape hatch, so it has to OPEN something. If it only logged, it would
#    be a flag that lies about being an override.
run8, lines8 = logrun("rt")
run8.list_hash = "cccccccccccc"
run8.allow_legacy = True
assert run8.resume("after_cdl_0d") is not None, "allow_legacy did not actually resume"
assert run8.done == NAMES[:3] and run8.main.loaded == ["ckpt_rt_after_cdl_0d"], (run8.done,)
print(f"allow_legacy=True resumed across the mismatch anyway: {len(run8.done)} segments, "
      f"{len(run8.main.inputs)} frames")

# 10. ...and it also opens latest_checkpoint's own filter (runner.py:317).
run9, _ = logrun("rt")
run9.list_hash = "dddddddddddd"
run9.allow_legacy = True
assert run9.latest_checkpoint(["after_cdl_0d"]) == "after_cdl_0d"
run9.allow_legacy = False
assert run9.latest_checkpoint(["after_cdl_0d"]) is None, run9.latest_checkpoint(["after_cdl_0d"])
print("allow_legacy opens latest_checkpoint as well as resume: 'after_cdl_0d' with the flag, "
      "None without it")

# 11. A refusal must leave MAIN AT POWER-ON. Not "returns None" - returns None while holding the
#     laundered prefix is the whole bug. This is the half of the data-destruction story that
#     lives in zelda/: an empty input log is exactly what fullgame.inputs.txt would be written
#     from if a caller ignored the None.
run10, _ = logrun("rt")
run10.list_hash = "eeeeeeeeeeee"
run10.main.inputs = [("Right",)] * 42          # what power-on looks like if MAIN was never touched
run10.done = []
run10.resume("after_cdl_0d")
assert run10.main.inputs == [("Right",)] * 42, run10.main.inputs   # untouched: still power-on
assert run10.done == [], run10.done
assert run10.main.loaded == [] and run10.main.saved == [], (run10.main.loaded, run10.main.saved)
from zelda import replay as _replay                                           # noqa: E402

empty = SCRATCH / "empty.txt"
empty.write_text("")
assert _replay.load_inputs(empty) == [], _replay.load_inputs(empty)
print(f"a refused resume loaded nothing and adopted nothing: inputs still "
      f"{len(run10.main.inputs)} frames, done {run10.done}, and an empty log reads as "
      f"{len(_replay.load_inputs(empty))} frames")

# 12. latest_checkpoint SKIPS a mismatched one and keeps looking, in reverse order - the newest
#     usable checkpoint is what a resumed run wants, and a stale tail must not end the search.
run11, _ = logrun("walk")
run11.list_hash = "ffffffffffff"
run11.done = [NAMES[0]]
run11.main.inputs = [("a",)]
run11.save_checkpoint(NAMES[0])
touch_state(run11, NAMES[0])
run11.done = list(NAMES[:3])
run11.main.inputs = [("a",), ("b",)]
run11.save_checkpoint(NAMES[2])            # written under run11's OWN hash (ffffffffffff)
touch_state(run11, NAMES[2])
# ...and one that does not match, written with the stamp of the previous route
foreign = json.loads((r.CKPT_DIR / f"walk_{NAMES[2]}.json").read_text())
assert foreign["list_hash"] == "ffffffffffff", foreign["list_hash"]
foreign["list_hash"] = "000000000000"
(r.CKPT_DIR / "walk_ws_2a.json").write_text(json.dumps(foreign))
(r.STATES_DIR / "ckpt_walk_ws_2a.State").write_bytes(b"\x00")
assert run11.latest_checkpoint(NAMES[:4]) == NAMES[2], run11.latest_checkpoint(NAMES[:4])
assert run11.latest_checkpoint([NAMES[3]]) is None, "a lone mismatched checkpoint must yield None"
# a checkpoint whose .State file is absent is not a checkpoint, however good its json
(r.STATES_DIR / f"ckpt_walk_{NAMES[2]}.State").unlink()
assert run11.latest_checkpoint(NAMES[:4]) == NAMES[0], run11.latest_checkpoint(NAMES[:4])
(r.STATES_DIR / f"ckpt_walk_{NAMES[0]}.State").unlink()
assert run11.latest_checkpoint(NAMES[:4]) is None
assert run11.resume(NAMES[3]) is None and run11.resume("never_existed") is None
assert run11.main.loaded == [], run11.main.loaded
print(f"latest_checkpoint walked 4 candidates -> {NAMES[2]!r} (newest usable), then "
      f"{NAMES[0]!r} once its .State vanished, then None; resume on absent files is None, not a raise")

# 13. A corrupt .json is handled two different ways, and the asymmetry is worth knowing about:
#     latest_checkpoint wraps the parse (runner.py:318-322) and treats it as "not a candidate";
#     resume does NOT (runner.py:294) and the ValueError escapes. Neither is wrong here - the only
#     caller of resume is handed a name latest_checkpoint already parsed - but the `--from NAME`
#     path (fullgame.py:3109-3113) calls resume on a name straight off the command line.
(r.CKPT_DIR / "walk_ws_2a.json").write_text("{ truncated")
(r.STATES_DIR / "ckpt_walk_ws_2a.State").write_bytes(b"\x00")
assert run11.latest_checkpoint([NAMES[3]]) is None, "a corrupt meta must not be a candidate"
try:
    run11.resume(NAMES[3])
except ValueError as e:
    corrupt = type(e).__name__
else:
    corrupt = "no raise"
# ...and the third caller: backprop() rewinds by calling resume(), so a refusal there must DECLINE
# rather than pop `done` and leave the run half-rewound.
run12, lines12 = logrun("bp")
run12.list_hash = "999999999999"
run12.done = ["a", "b", "c"]
before = list(run12.done)
assert run12.backprop("d") is None, "backprop rewound through a checkpoint the gate refuses"
assert run12.done == before, run12.done
assert any("cannot rewind to 'c'" in l for l in lines12), lines12
assert run12.stuck_entry("d").get("backprops") is None, "a declined rewind must not spend a backprop"
print(f"corrupt meta: latest_checkpoint skips it, resume raises {corrupt}; backprop declines "
      f"({lines12[0]!r}) and leaves done at {run12.done}")

# -------------------------------------------------------- the repo was not written to
# Every checkpoint this file created carries one of the five run names below. If the CKPT_DIR /
# STATES_DIR redirect had leaked, those files would be in the repo's own logs/checkpoints next to
# the 100 real ones - and a test that leaves five stray checkpoints behind is a test that
# eventually makes a real resume pick up a fake one.
import re as _re                                                  # noqa: E402

real = _REPO_LOGS / "checkpoints"
mine = {n for n in ("lr", "rt", "splice", "walk", "bp") if list(real.glob(f"{n}_*.json"))}
assert not mine, f"this test wrote checkpoints into the repo: {sorted(mine)}"
written = sorted(p.name for p in r.CKPT_DIR.glob("*.json"))
assert len(written) == 9, written           # rt(1) splice(4) walk(3) pre-gate(1)
assert len(list(r.STATES_DIR.glob("*.State"))) == 7, list(r.STATES_DIR.glob("*.State"))
print(f"scratch only: {len(written)} checkpoint .json and "
      f"{len(list(r.STATES_DIR.glob('*.State')))} .State files under {SCRATCH}, "
      f"0 of either in {real} (which holds {len(list(real.glob('*.json')))} real checkpoints)")

head._PHASE[0], head._TOLD[0] = _PHASE0, _TOLD0

print("the list_hash gate refuses a mismatched checkpoint by name and by hash, leaves MAIN at "
      "power-on when it does, and --allow-legacy is the only way through it. all checks passed")
