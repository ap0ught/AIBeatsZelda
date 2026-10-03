# `test_runner_stages.py`

Staged fights: one room of Darknuts, searched one kill at a time, straight into MAIN's input log.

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

---

    python3 testing/test_runner_stages.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
