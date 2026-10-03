# `test_runner_finish.py`

`run.finish()`: what the last thing the run does actually proves, and what it cannot.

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

---

    python3 testing/test_runner_finish.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once
- writes a file

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
