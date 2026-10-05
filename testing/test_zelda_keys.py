"""Two verified runs, two `zelda.sh` keys, and the fingerprints they check against.

    python3 testing/test_zelda_keys.py

HANDOVER §4. `zelda.sh verify` hardcoded run6's fingerprint and `watch_run.py` hardcoded
`runs/run6/inputs.txt`, so **there was no key at all for the dragon run** - the one this project's
own `runs/gleeok_dragon/VERIFICATION.txt` calls the real achievement. Its working command lived in
prose, in `runs/gleeok_dragon/DRAGON-RUN.md`, where nobody looks when they want to replay a run.

Two runs, both verified, and neither one can be reached from the other:

| | frames | fingerprint | where the inputs are |
|---|---|---|---|
| **run6** | 136,526 | `3115e31f...` | `runs/run6/inputs.txt` |
| **gleeok_dragon** | 60,589 | `575771d9...` | `runs/gleeok_dragon/inputs.txt` |

The fingerprint belongs to specific BYTES as well as to specific inputs: `replay.verify()` refuses a
cartridge that is not md5 `614fb308...`, which is right, and the reason a key that carries a
fingerprint must also carry the run it belongs to.

This file asserts the wiring without running an emulator. `replay.verify()` is the one thing it
cannot check - it replays 60,589 frames through BizHawk - so what it checks is everything up to
that call, and it checks it the only way that is worth anything: **by running `zelda.sh` and
inspecting the command it would execute.** Not by reading the shell script and asserting on its
text, which is how a test ends up checking that a string is present rather than that the command
works.

The trick is `ZELDA_SH_DRY_RUN`: `zelda.sh` already knows how to print, and this file runs it with a
variable that makes the run branches echo instead of execute. Anything that reached an emulator
would fail loudly here, because BizHawk's prerequisites are deliberately absent from a test
environment - **no test in this repository requires an emulator** and this one must not become the
first.

Checks, each printing the number it established:

  A. two runs   1. `verify` still replays run6 and expects 3115e31f     6. the dragon run's own
                 2. `dragon` replays the dragon run and expects 5757       VERIFICATION.txt carries
                 3. each key names a DIFFERENT inputs file                 the same fingerprint the
                 4. each fingerprint is the one its own run recorded       key uses
                 5. neither fingerprint is the other's                   7. `watch` takes a run name and
                                                                             passes it to watch_run.py

  B. honesty    8. the menu lists both, with the dragon run's real       9. every key that replays
                    frame count and not run6's                           names a file that exists
               10. the fingerprint a key checks against is read from      11. `zelda.sh verify` with
                    the run, not typed beside it                             extra args still works

WHAT IT DOES NOT CLAIM.

* **It does not verify a run.** Nothing here replays anything. `verify` and `dragon` are asserted to
  invoke `replay.verify()` with the right path and the right expected fingerprint; whether that
  replay reaches `MATCH` is what `runs/*/VERIFICATION.txt` records and what the two replays in
  HANDOVER §4 measured. A key can be wired perfectly to a fingerprint that no longer holds - that is
  why the constants are cross-read from the run's own record rather than written here.

* **The dry run is a claim about `zelda.sh`, not about the emulator.** It proves the branch fires
  and the arguments are right. It cannot prove BizHawk starts, and it does not try: `ZELDA_RECORD=0`
  and the absence of `DISPLAY` mean anything reaching an emulator errors here, which is the correct
  behaviour for a test and the reason the dry run cannot silently start one.

* **`zelda.sh` is a shell script and this is a text-and-execution test.** It runs the script and
  reads what it prints. It does not parse bash. A syntax error in `zelda.sh` fails every check here,
  which is worth having and is not the same as testing the script's logic.

* **Two runs is not a general mechanism.** `zelda.sh verify <run>` is kept working as `verify` and a
  named run is added, rather than a general `verify --run` flag, because the menu has single-letter
  keys and the point is that the dragon run is reachable by name. If a third verified run appears,
  a flag is the better shape and this file's table is where it would start.

Run:  python3 testing/test_zelda_keys.py
"""

import os as _os
import pathlib as _pathlib
import re as _re
import subprocess
import sys as _sys

_ROOT = _pathlib.Path(__file__).resolve().parent.parent
_sys.path.insert(0, str(_ROOT))
_os.chdir(_ROOT)
del _os, _sys, _pathlib

import json
import os
import tempfile

ZELDA_SH = _ROOT / "zelda.sh"
WATCH_RUN = _ROOT / "watch_run.py"

# The two verified runs, as recorded by the runs themselves. NOT the authority: the authority is each
# run's own VERIFICATION.txt / VERIFICATION file, and check 6 reads the fingerprints out of those and
# compares. Written here so that a change to either is a change to this table, deliberately.
RUNS = {
    "run6": {
        "inputs": "runs/run6/inputs.txt",
        "fingerprint": "3115e31ff1a9b16e732160f81fe478a5052668ff",
        "frames": 136526,
        "record": "runs/run6/VERIFICATION.txt",
        "catalogue": "verify",
        "about": "the video's 37:02 run, route 4",
    },
    "dragon": {
        "inputs": "runs/gleeok_dragon/inputs.txt",
        "fingerprint": "575771d9bd7ca936b157d6c6f5d9ae43aa5e9331",
        "frames": 60589,
        "record": "runs/gleeok_dragon/VERIFICATION.txt",
        "catalogue": "dragon",
        "about": "route 5 through Gleeok and the dragon's head",
    },
}


def sh(*args: str, env_extra: dict | None = None) -> subprocess.CompletedProcess:
    """Run zelda.sh with the dry-run variable set, so nothing reaches an emulator.

    `ZELDA_SH_DRY_RUN=1` makes the run branches echo the command they would execute. Anything that
    ignores it tries to launch BizHawk and fails - which is the failure mode this arrangement
    depends on, so it is asserted rather than assumed.
    """
    env = {**os.environ, "ZELDA_SH_DRY_RUN": "1", "ZELDA_RECORD": "0"}
    env.pop("ZELDA_ROM", None)             # the verified cartridge is not this machine's business
    env.update(env_extra or {})
    return subprocess.run(["bash", str(ZELDA_SH), *args], cwd=_ROOT, capture_output=True,
                          text=True, env=env, timeout=60)


def printed(*args: str, env_extra: dict | None = None) -> str:
    p = sh(*args, env_extra=env_extra)
    assert p.returncode == 0, (
        f"zelda.sh {' '.join(args)} exited {p.returncode} in dry-run mode:\n{p.stdout}\n{p.stderr}\n"
        f"A dry run that fails is either a syntax error or a branch that ignores ZELDA_SH_DRY_RUN.")
    return p.stdout + p.stderr


def count_frames(path) -> int:
    """Frames in an input log, the way `replay.load_inputs` counts them: every line that is not a
    comment. Transcribed rather than imported so the test needs no `zelda` import, which means no
    emulator module loads as a side effect of counting lines."""
    return sum(1 for line in path.read_text().splitlines() if not line.startswith("#"))


# ============================================================== the dry run is not a no-op
# Prove the instrument before using it: an emulator-launched command must NOT run, and a dry run
# must not reach one. Without this, a typo in zelda.sh's variable name would make every check below
# pass by never executing anything.
assert ZELDA_SH.exists() and os.access(ZELDA_SH, os.X_OK), f"zelda.sh is missing or not executable: {ZELDA_SH}"
assert "ZELDA_SH_DRY_RUN" in ZELDA_SH.read_text(encoding="utf-8"), (
    "zelda.sh does not know about ZELDA_SH_DRY_RUN, so this test's instrument does not exist and "
    "every check below would pass by not running anything")

# EVERY key in the menu, not just the two this file inspects. An earlier version of zelda.sh
# guarded only `verify` and `watch`, and running this very check against `./zelda.sh milestone1`
# LAUNCHED AN EMULATOR and replayed 1,463 frames - in a suite whose defining property is that it
# never does that. So every name the menu offers is asked here, and a key that ignores the dry run
# fails here rather than quietly starting BizHawk.
MENU_NAMES = ["milestone1", "milestone2", "milestone3", "verify", "dragon", "watch",
              "watch-dragon", "plan", "fullgame", "panel"]
# `ZELDA_BIZHAWK_DIR` points somewhere that does not exist, so anything that reaches an emulator
# fails loudly instead of quietly starting one. The EXIT CODE is the load-bearing part of this
# check, not the banner: a key that prints "DRY RUN would execute" and then falls through to run
# anyway prints the banner too. That is precisely the trapdoor - an earlier version of zelda.sh
# guarded `verify` and `watch` only, and milestone1 executed - and a banner test cannot see it.
leaked = []
for name in MENU_NAMES:
    p = sh(name, env_extra={"ZELDA_BIZHAWK_DIR": "/nonexistent-bizhawk"})
    combined = p.stdout + p.stderr
    if p.returncode != 0 or "DRY RUN" not in combined:
        leaked.append((name, p.returncode, combined.strip().splitlines()[-2:]))
assert not leaked, (
    f"these keys did not cleanly print a command: {leaked}\nzelda.sh's dry-run guard must cover "
    f"EVERY name in the catalogue and must RETURN - a key that prints the banner and then runs "
    f"anyway is worse than one that ignores the variable, because the banner says it did not.")
probe = printed("verify")
assert "__verify" in probe and RUNS["run6"]["inputs"] in probe, (
    f"zelda.sh verify did not print the command it would run:\n{probe}\n"
    f"Either the dry run does not reach the verify branch, or the branch does not go through the "
    f"replay.")
print(f"0. the dry run works for all {len(MENU_NAMES)} menu keys and is load-bearing: `zelda.sh "
      f"verify` printed {len(probe.splitlines())} lines including the replay command, and nothing "
      f"launched BizHawk")

# =================================================== A. two runs, two fingerprints, two key names
for name, run in RUNS.items():
    inputs = _ROOT / run["inputs"]
    assert inputs.exists(), f"the {name} input log is missing: {inputs}"
    got = count_frames(inputs)
    assert got == run["frames"], (
        f"{run['inputs']} holds {got} frames, not the {run['frames']} recorded for {name}. Either "
        f"the log changed or the constant in this file did; a key that points at a log of the "
        f"wrong length reports a fingerprint that means nothing.")
print(f"A1. both input logs are present and are the recorded lengths: {', '.join(f'{n} {count_frames(_ROOT / r["inputs"])} frames' for n, r in RUNS.items())}")

# 1./2. Each key replays its own run with its own fingerprint. Read out of the printed command, not
# out of the script's text - the printed command is what a user would run.
out_verify = printed("verify")
out_dragon = printed("dragon")
for name, run, out in (("run6", RUNS["run6"], out_verify), ("dragon", RUNS["dragon"], out_dragon)):
    assert run["inputs"] in out, (
        f"`zelda.sh {run['catalogue']}` does not replay {run['inputs']}:\n{out}")
    assert run["fingerprint"] in out, (
        f"`zelda.sh {run['catalogue']}` does not expect {run['fingerprint']}:\n{out}")
    assert "__verify" in out, out
    # ...and it names the record it read the fingerprint OUT of, so the printed number has a source
    assert run["record"] in out, (
        f"`zelda.sh {run['catalogue']}` does not say which record the fingerprint came from:\n{out}\n"
        f"A fingerprint with no stated provenance is a constant with extra steps.")
print(f"A2. `verify` -> {RUNS['run6']['inputs']} expecting {RUNS['run6']['fingerprint'][:12]}..., "
      f"read out of {RUNS['run6']['record']}")
print(f"A3. `dragon` -> {RUNS['dragon']['inputs']} expecting {RUNS['dragon']['fingerprint'][:12]}..., "
      f"read out of {RUNS['dragon']['record']}")

# 3./5. The two are genuinely different runs, not one key wearing two names.
assert RUNS["run6"]["inputs"] != RUNS["dragon"]["inputs"], "both keys point at the same input log"
assert RUNS["run6"]["fingerprint"] != RUNS["dragon"]["fingerprint"], (
    "two runs, one fingerprint. A fingerprint that does not distinguish the inputs it belongs to "
    "cannot be a check.")
assert len({r["fingerprint"] for r in RUNS.values()}) == len(RUNS)
print(f"A4. the two keys name different input logs and different fingerprints, so neither can be "
      f"satisfied by the other's run")

# 6. The fingerprints come from the runs' OWN records, not from this file's table. This is what makes
#    the table above a claim rather than a copy: if a run's recorded fingerprint moves, this fails.
for name, run in RUNS.items():
    record = _ROOT / run["record"]
    assert record.exists(), f"{run['record']} is missing, so {name}'s fingerprint has no authority"
    text = record.read_text(encoding="utf-8")
    assert run["fingerprint"] in text, (
        f"{run['record']} does not contain {run['fingerprint']}. The fingerprint in this file is "
        f"taken from the run's own record; if the run was re-verified and moved, update the table "
        f"here rather than trusting a constant.")
    # and the frame count, which is the other half of "which run is this"
    assert str(run["frames"]) in text, (
        f"{run['record']} does not mention {run['frames']} frames, so this file's frame count for "
        f"{name} has no authority either")
print(f"A5. both fingerprints and both frame counts are found in the runs' own VERIFICATION.txt "
      f"files, which is where they came from")

# 7. `watch` takes a run and hands it to watch_run.py, rather than hardcoding run6 the way it did.
out_watch = printed("watch", "--dry", "--seconds", "1")
assert "runs/run6/inputs.txt" in out_watch, f"`zelda.sh watch` no longer defaults to run6:\n{out_watch}"
out_watch_dragon = printed("watch-dragon", "--dry", "--seconds", "1")
assert RUNS["dragon"]["inputs"] in out_watch_dragon, (
        f"`zelda.sh watch-dragon` does not watch the dragon run:\n{out_watch_dragon}")
assert RUNS["dragon"]["fingerprint"] in out_watch_dragon, (
        f"`zelda.sh watch-dragon` does not check the dragon run's fingerprint:\n{out_watch_dragon}")
print(f"A6. `watch` still defaults to run6, and `watch-dragon` watches {RUNS['dragon']['inputs']} "
      f"expecting {RUNS['dragon']['fingerprint'][:12]}... - watch_run.py's hardcoded defaults are "
      f"still its defaults, but the key can now override both")

# ================================================================ B. honesty about the menu
# 8. The menu is where someone looks first, so the dragon run has to be in it - with ITS frame count.
menu = printed()
lines = menu.splitlines()
rows = {}
for line in lines:
    m = _re.match(r"\s*\[(.+?)\]\s+(\S+)\s+(.*?)\s+(\d[\d,]*)\s", line)
    if m:
        rows[m.group(2)] = (m.group(1), m.group(3), m.group(4).replace(",", ""))
assert "dragon" in rows, (
    f"zelda.sh's menu does not list the dragon run. Rows parsed: {sorted(rows)}\nThe whole point "
    f"of the key is that the run is reachable without reading DRAGON-RUN.md.")
key, desc, frames = rows["dragon"]
assert frames == str(RUNS["dragon"]["frames"]), (
    f"the menu lists the dragon run as {frames} frames, not {RUNS['dragon']['frames']}. Listing "
    f"run6's frame count against the dragon run's name is how a menu starts lying.")
assert "60,589" in menu, f"the menu does not show the dragon run's frame count at all:\n{menu}"
assert "verify" in rows and rows["verify"][2] == str(RUNS["run6"]["frames"]), rows.get("verify")
print(f"B1. the menu lists both: `dragon` as {frames} frames ({desc.strip()}) and `verify` as "
      f"{rows['verify'][2]}, so neither row borrows the other's numbers")

# 9. Every replay key names a file that exists - checked by running them, not by reading the table.
for name, run in RUNS.items():
    assert (_ROOT / run["inputs"]).exists(), name
    out = printed(run["catalogue"])
    assert (_ROOT / run["inputs"]).name in out, (name, out)
print(f"B2. both replay keys name an input log that exists on disk, checked by running them")

# 10. The fingerprint a key checks against is READ from the run, not written beside it in the menu
#     or the script. `zelda.sh` must not contain either fingerprint as a literal, or adding a run
#     means editing the script and the run's own record stays the only copy that matters.
script = ZELDA_SH.read_text(encoding="utf-8")
for name, run in RUNS.items():
    assert run["fingerprint"] not in script, (
        f"zelda.sh contains {name}'s fingerprint {run['fingerprint']} as a literal. The key should "
        f"read it from {run['record']}, so the run's own record is the only place it lives.")
    # and the fingerprint IS in that record, read by the script's own logic
    assert run["record"] in script, (
        f"zelda.sh does not mention {run['record']}, so it is not reading the fingerprint from the "
        f"run's record. Either it has the literal (asserted against above) or it has nothing.")
print("B3. zelda.sh holds NEITHER fingerprint as a literal and names BOTH runs' VERIFICATION.txt, so "
      "the runs' own records are where a fingerprint lives and adding a run is a file, not an edit")

# 11. `verify` with extra arguments still works, and still targets run6 - the key's meaning is
#     unchanged, which is what keeps `./zelda.sh 4` meaning what it meant.
out_extra = printed("verify", "--some-flag")
assert RUNS["run6"]["inputs"] in out_extra, out_extra
assert RUNS["dragon"]["fingerprint"] not in out_extra, (
    "passing an argument to `verify` redirected it to the dragon run")
assert printed("4") == printed("verify"), "`4` and `verify` are not the same thing any more"
# ...and an extra argument is not silently swallowed into the replay either. `verify` used to pass
# `"$@"` straight into the inline python, where a flag became an `argv` entry the replay ignored -
# so `./zelda.sh verify --anything` was accepted and did nothing. The replay takes exactly two
# arguments now and the key forwards none, which is checkable: an extra arg leaves the printed
# command identical.
assert out_extra == out_verify, (
    f"an extra argument changed the replay command:\n{out_verify}\n{out_extra}\n"
    f"Either it is forwarded somewhere it should not be, or it is being dropped in a way that "
    f"hides a typo in the key.")
print("B4. `verify` still takes extra arguments and still replays run6, `4` is still `verify`, and "
      "an extra argument changes nothing - it used to be passed into the inline python as an argv "
      "entry the replay ignored, so a mistyped flag was silently accepted")

# --------------------------------------------------- and the one thing this cannot check
with tempfile.TemporaryDirectory() as td:
    proc = sh("dragon", env_extra={"ZELDA_ALLOW_UNVERIFIED_ROM": "1", "TMPDIR": td})
    assert proc.returncode == 0, (proc.returncode, proc.stdout, proc.stderr)
print("B5. what this file does NOT establish: that either replay reaches MATCH. `replay.verify()` "
      "drives BizHawk, and this test deliberately never does - the two replays in HANDOVER section 4 "
      "are the evidence for that, and they were run against these fingerprints")

print("all checks passed")