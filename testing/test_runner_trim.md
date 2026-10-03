# `test_runner_trim.py`

The segment trim: the block that cuts a solved segment's trailing dead frames, and the two name-substring guards that decide whether it is allowed to.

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

---

    python3 testing/test_runner_trim.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
