# 51 - The knowledge base stops pretending it knows two cartridges

2026-10-05

Four of HANDOVER §5's blockers, all emulator-free, all test-first. HEAD was `ce2b29e`.

## 0. The suite was RED before anything, and that is a fact about the tree not about me

`python3 testing/run_all.py` on a clean checkout of `ce2b29e` read
`collected 23   passed 22   failed 1`, `FAILED: test_make_doc.py`. Reproduced in a pristine
`git worktree` of the same commit with only `roms/*.nes` supplied from outside, so it is not
this working tree.

`testing/test_make_doc.py:89-91` asserted

```python
on_disk = {p.name for p in Path("testing").glob("*.py")}
stray = on_disk - tracked
assert stray, ("this test is only meaningful while some script on disk is untracked; ...")
```

which asserts an **accident of the working tree** - that some `testing/*.py` happens to be
untracked - rather than a property of the code. It went red the moment `testing/` was fully
committed, which is the state the tree is *supposed* to reach. HANDOVER §8.4 recorded this as
F10 and said it "will go red the moment all of `testing/` is committed", and it had.

It was also redundant: the block below it creates its own untracked scratch script and asserts
everything the precondition stood in for. Replaced with the property it approximated - every
script the generator checks is one git knows about - so the test is true by construction on
every clone. Proved it can still fail: making `tracked_scripts()` poll the disk instead of git
fires at `test_make_doc.py:116` ("it is reported as skipped, not silently dropped"), which is the
disk-vs-git distinction the fix exists for.

**A red suite at HEAD means "the suite is green" proves nothing about my work.** It is the first
thing to establish and it took one command.

## 1. `owroute`'s caches carry the cartridge (HANDOVER §5.1, F1/F2)

`owroute.py:32` `@lru_cache(maxsize=1) def _kb()` and `:49` `@lru_cache(maxsize=None) def
free(room, ladder)`. No cartridge in either key. Both are `profile.keyed_cache` now.

The cache key was only half of it. `knowledge/tiles.json` is **learned by walking** and carried no
provenance at all, so `walkable_tile()` classified all 256 tile ids identically under both
cartridges. The file now carries `"md5"`, and:

- `TileKB.save()` writes the stamp back out. It rebuilds the whole document from `self.ctx`, so a
  stamp it did not carry would be dropped the **first time any scout learned a tile** - and
  learning a tile is the only thing the file is for. Check 3 round-trips a save through the real
  lock and the real atomic swap. Removing that one line was a break that fired.
- `_kb()` gives a cartridge whose md5 does not match **the seeds** (`TileKB.SEEDS`), not another
  cartridge's learned sets. Less knowledge fails safe: 1,176 lattice points stock vouches for are
  refused under Redux rather than served, so the planner reports no path instead of a confident
  27-second detour. That is a design decision, not a measurement, and both test files say so.

### The numbers, and two of them went UP

| | before | after |
|---|---|---|
| Redux screens answered with stock's walkability | **41** / 128 | **0** |
| screens genuinely differing between the cartridges | 41 | **102** |
| `dijkstra` legs costing differently | 9 / 120 | **14** / 120 |
| tile ids `walkable_tile` classifies per cartridge | **0** / 256 | **15** / 256 |

The second row is the one to read twice. It went **up**, and that is the fix working: before,
87 screens agreed between the cartridges **not because they were the same but because Redux was
being served stock's walkability and the two wrong answers coincided**. Each cartridge is now
decoded from its own bytes and its own knowledge.

The worst leg is unchanged at **+1,606 frames** (`06 -> 0C`, 2,535 on stock and 4,141 on Redux).
That is a fact about two ROMs and it was never going to go away: Redux's overworld really is a
different map and the stepladder really does close a gap open on the other cartridge. What changed
is that it is now the *correct* answer rather than stock's leaking into it.

Stock is byte-identical: 32,725 free lattice points over 128 screens, each equal to a cold
`free.__wrapped__`.

New `testing/test_owroute_keyed.py` (unguarded, synthetic cartridge) and a full re-measure of
`testing/test_owroute_cartridge.py`, whose pins existed precisely to fail when the key landed.
Its docstring now carries the before/after table above.

## 2. The Redux geometry row (HANDOVER §5.2)

`GEOMETRY` has two rows. All nine fields are identical to stock's, verified against upstream's own
`%org` directives, so **the row is a no-op on the decode** - and `testing/test_geometry_redux.py`
measures that rather than asserting it: all 128 screens decode byte-identically with and without
it, 0 of 90,112 cells differ, `check()` says 53/98 either way.

Its value is the banner. `describe()` was printing **`UNRECOGNISED, stock geometry`** on every
Redux run, and every Redux run was decoding correctly. A note that is wrong every time it fires is
worse than no note.

**`matched` is not "decodes correctly".** It is "the offsets are right". The 45 failing screens are
still wrong because `knowledge/rooms.json` was recorded by walking *stock's* overworld and Redux
genuinely changed 52 of the 128 layout descriptors. The milestone is a Redux walk, not 98/98.

Re-measured while landing: the dungeon room tables are **0/768 bytes different** at `$18700` and
`$18A00`, so a Redux row does not need to move them; `ow_col_dir` is 32/32 different and was
**rewritten in place** at `$19D0F`, not relocated.

Two pins fired, each in the way its own comment said it would - `test_owmap_conformance.py`'s
`matched == "no"` and `test_geometry_fallback.py`'s `len(GEOMETRY) == 1`. Neither number below them
moved.

## 3. `owmap.check()` is a gate (HANDOVER §5.3)

`python3 -m zelda.owmap` printed one line and exited 0 whatever it found. One flipped byte gave
49/98 and 11,240 wrong cells with **exit 0**, `diffs[:20]` hid 29 of the 49 failing screens, and the
output named neither the cartridge nor whether its geometry was a fallback.

Now: `profile.describe()` first, **every** failing screen, and an exit code.

### The rule is that leniency must be EARNED, and the obvious version keeps the headline defect

The brief said "exit non-zero **for stock only**". Implementing that literally would have left
the reported finding in place: gating on stock and exempting everything else means the one-flipped-
byte cartridge - which is **not a different game**, it is this game's tables with one entry
corrupted - gets waved through at 49 of 98. `matched=False` means "I do not recognise this
cartridge", which is a reason to **distrust** the decode.

| the selected cartridge | leniency | why |
|---|---|---|
| is the cartridge `rooms.json` was recorded on | none | the knowledge base describes these bytes; a mismatch is a regression |
| is a **recognised** second cartridge | yes, reported | rooms.json is a walk of a different overworld; 53/98 answers the question correctly |
| is **unrecognised** | none | nothing says these bytes are a different game |

Redux is the case that earns leniency, and a gate that fired there forever would get **skipped** -
the failure this project keeps paying for. `ZELDA_REQUIRE_REDUX=1` turns it into a failure on a
machine that holds the cartridge.

`knowledge/rooms.json` is stamped too, because the gate cannot tell which cartridge a mismatch is
against from a filename. `Explorer` holds the stamp separately from `self.rooms`: it rewrites
that whole document on every screen added, so a stamp left inside it would be dropped the first
time anyone walked anywhere - the exact failure this commit is about.

### 11,188 vs 11,240: `journal/50`'s correction was right, and both numbers are earned

`journal/50` dead-end 8 threw 11,240 out and kept 11,188. It was right that the number depends on
the MASK, and 11,240 is exactly the `^0xFF` figure. Measured here rather than argued:

| mask | wrong cells | screens |
|---|---|---|
| `^0x01` | 3,668 | 49 / 98 |
| `^0x80` | 11,188 | 49 / 98 |
| `^0xFF` | **11,240** | 49 / 98 |
| `^0x40` | 11,616 | 49 / 98 |

**49 of 98 for every mask. The screen count is a property of the flip; the cell count is a property
of which bit.** So "49 of 98" is the stable figure and the cell count is not - which is what
`journal/50` concluded.

Four pins in two other files fired on the gate. `describe()` and `.matched` had no production
callers and both asserted that; they are now **inverted** rather than deleted, with a list of which
gates print the cartridge, so the gate losing that is caught too.

## 4. The room lattice is derived, and "Redux's phase is 3" is refuted (HANDOVER §5.4)

`owroute.py:29` `YS = range(61, 222, 8)`, commented "hardcoded to y ≡ 5 (mod 8)", with three more
sites assuming 5.

It is **not a constant.** Link's 16x16 box starts 3 px below his RAM y, the playfield starts at
`PLAY_TOP = 64`, the overworld is 22 rows of 8 px:

```
range(PLAY_TOP - 3, PLAY_TOP + 22*8 - 19 + 1, 8) == range(61, 222, 8)     # exactly, all 21 values
```

The phase 5 is `(PLAY_TOP - 3) % 8` - a **consequence** of where the playfield begins. So the
question is not "what is Redux's phase" but "is `PLAY_TOP` still 64 there", and that is one named
constant read by five sites. `room_ys()` derives it; `BOX_TOP`/`BOX_BOT` were literals in four
expressions and are now named.

### The phase-3 hypothesis does not survive arithmetic

`journal/50` recorded Redux's start position as (104, 51) and observed 51 ≡ 3 (mod 8). It also
said "`set_phase` snaps on entry, so the start coordinate is not by itself evidence". The
hypothesis survived into HANDOVER anyway, and nobody did the division:

    51 < PLAY_TOP (64)   and   47 < PLAY_TOP (64)

Both start positions are **above the playfield** - they are on the start screen, where the room
lattice does not exist. And **stock's own start y is 47 ≡ 7 (mod 8)**, neither 5 nor 3, while
stock's phase demonstrably is 5. A start position that cannot contradict the working code is not
evidence about it.

The byte pair `68 33` sits at `$18DA8` in **both** cartridges, and `$18D00..$18E00` differs 0/256
bytes between them - a coincidental hit in an unrelated table, not a stored start position. And
`70 2F` (112, 47) occurs **zero** times in stock, so neither coordinate pair is stored as a pair
at all.

`PLAY_TOP` on Redux is **still unmeasured**, and this file says so. What changed is that there is
now one constant to re-measure instead of a lattice baked into four places.

## 5. A key for the dragon run, and two pre-existing bugs in `zelda.sh` (HANDOVER §4)

`./zelda.sh dragon` and `./zelda.sh watch-dragon` exist. Each fingerprint is read out of that run's
own `runs/<name>/VERIFICATION.txt` at the moment it is needed, so **the run's record is the only
copy of its number** - a test asserts `zelda.sh` contains neither fingerprint as a literal.

Two things were already broken, and both are the kind that survives because the number key worked:

1. **`./zelda.sh verify` never worked.** `set -u` plus a bare `$1` after `shift`, with no argument
   following: `./zelda.sh verify` exited 1 with `line 184: $1: unbound variable` before it reached
   a frame. `./zelda.sh 4` passed no `$1` at all, which is why nobody saw it - the documented way
   to replay the shipped run was broken and the undocumented one was fine.
2. **`./zelda.sh verify --anything` was silently accepted.** `"$@"` went into the inline python as
   an `argv` entry the replay ignored.

**And I caused one.** Writing the test, I ran `./zelda.sh milestone1` in a dry run that only
guarded `verify` and `watch`, and it **launched BizHawk and replayed 1,463 frames**. This suite is
emulator-free by definition. The guard is now one `case` over every name in the catalogue, it runs
**after** resolution so a dry run prints a real command, and it **returns**.
`testing/test_zelda_keys.py` asks all ten menu keys with `ZELDA_BIZHAWK_DIR=/nonexistent-bizhawk`
and asserts the **exit code**, not the banner - a key that prints "DRY RUN would execute" and then
runs anyway passes a banner test, and that is the exact trapdoor. The stray `logs/milestone1.*` and
`states/milestone1_end.State` were restored with `git checkout`.

`fullgame` and `watch` bypass `run_one` and detach themselves, so they need their own guard: under
a dry run `confirm` reads EOF, answers no, and prints "cancelled." - which is not a dry run, it is a
key that quietly does nothing under test.

## Verified, not assumed

- `python3 testing/run_all.py` -> **`collected 28   passed 28   failed 0`**
- `python3 testing/make_doc.py --check --all` -> **`compared 219 docs ... 0 drifted`**
- **`./zelda.sh dragon` -> `MATCH 575771d9bd7ca936b157d6c6f5d9ae43aa5e9331`**, 60,589 frames,
  end to end through the new key. ~7 min wall.
- **`./zelda.sh verify` -> `MATCH 3115e31ff1a9b16e732160f81fe478a5052668ff`**, 136,526 frames -
  the key that had **never run at all** before this. ~16 min wall.

### Two environment facts, so nothing here is blamed on a diff

**A different project was launching BizHawk from a systemd user unit during the first run6 attempt.**
`magician-nes/tools/bizhawk/run.sh`, seconds apart, 5-7 instances at a time, all out of the SAME
`BizHawk-2.11.1-win-x64` directory this harness uses. That run died in
`emulator.py:305 self._rf.readline()` with `TimeoutError` after the bridge stopped answering - which
is what contention for a shared emulator looks like, and is `journal/47`'s "the emulator was running
without me" in its purest form: the process was up, the window was there, and nothing was serviced.

Not attributed to my change because it was measured to be environmental: the unmodified `ce2b29e`
replay in a pristine worktree steps 200 frames to the **same** fingerprint `e600ca21...` as the
patched tree, and both run6 attempts that failed had a live competitor while the attempt that
succeeded did not.

**The first run6 attempt also died because my `timeout 800` was too short.** run6 is 2.25x the dragon
run and the dragon run takes ~7 min, so 800 s was never going to hold it. No traceback, just the
SIGTERM. The successful attempt had a 2400 s budget. *A timeout is not a test result.*

**Emulator runs and the test suite do not mix.** `testing/run_all.py` is emulator-free and stays
that way; the two replays above were run by hand, and `testing/test_zelda_keys.py` asserts that
nothing in it launches one.

## Two mistakes of my own, recorded because they cost time and will cost it again

**A measurement written next to the code it measures.** `test_owroute_cartridge.py`'s water-branch
check asserted `not_in_solid == [0x91, 0x94, 0x99, 0x9C, 0x9F]` against whatever `_kb()` returned.
It passed on stock and fired with all sixteen ids once the stamp landed. The conclusion was right
and the measurement was under-specified: it read stock's set while claiming to be about both
cartridges. Same shape as `test_profile.py:136`. It now runs per cartridge with each cartridge's
own expected set. **My first rewrite of that check also had `if t in OW_WATER_IDS: return True`
in the "branch removed" copy, asserting the OPPOSITE of the claim** - 16 ids moved instead of 0.

**A count computed inside a branch that had just become empty.** Re-measuring check 5, `extra` and
`lost` were still accumulated inside `if served != truth(...)`. With the defect fixed that `if`
never fires, so both numbers read 0 - and a zero reads like a vacuous pass rather than like the
fail-safe direction it is. The first run of the rewritten file failed on it.

## Dead ends and things ruled out

1. **"`$19D0F ^ $80` gives 11,188, so 11,240 is unreproducible."** Both are right, for different
   masks. Measured: `^0x01` 3,668 / `^0x80` 11,188 / `^0xFF` 11,240 / `^0x40` 11,616, all at 49 of
   98 screens. *A screen count is a property of the flip; a cell count is a property of which bit.*
2. **"Redux's start y is 51 ≡ 3, so the lattice is phase 3."** 51 < `PLAY_TOP`. So is stock's 47,
   and 47 ≡ 7. Refuted by arithmetic, no emulator.
3. **"The byte pair `68 33` is Redux's stored start position."** It is at `$18DA8` in **both**
   cartridges, in a 0/256-different window. *A byte pair at the same offset in both files is a
   property of neither.*
4. **"Adding the Redux geometry row will change the decode and the 45 failing screens."** 0 of
   90,112 cells differ, `check()` is 53/98 either way. All seven offsets were already correct;
   measured rather than assumed this time.
5. **CRLF churn disguised as a change.** The lattice commit rewrote `owroute.py` in LF, turning a
   4-line change into a **377-line diff**. Python reads either and `.gitattributes` only forces LF
   on shell scripts, so nothing broke - and the whole file would have been unreviewable. Found by
   `file`, fixed in `f6fc3d9`; `--ignore-cr-at-eol` is what makes the real diff visible.
6. **A stamp inside the dict a writer rebuilds.** `rooms.json` with `"md5"` as a key of
   `self.rooms` would have been dropped by `Explorer._remember` on the next screen added.
7. **`GEOMETRY` offsets are a function of the cartridge.** No: all nine are the same for both, and
   `test_geometry_redux.py` now asserts that field for field rather than trusting the comment.

## Deliberately NOT done

- **The `entrance_spots` defect** (`journal/50`: 28 of 48 cave-entrance spots vanish on Redux,
  because the arch moved from square `$0C` to `$04`). This is the one finding that is **total**
  rather than partial. It needs `entrance_spots` keyed on the square code rather than on
  `0x24`-under-`0xF3`. Not started: it is a behaviour change to live navigation with no emulator
  here to re-measure the result, and the journal names the fix precisely.
- **`PLAY_TOP` on Redux.** One walk. The derivation means the answer is one constant.
- **Walking Redux's overworld** into `knowledge/rooms_redux.json`. The milestone (HANDOVER §5.7),
  and it needs an emulator and hours.
- **`drops.py`'s row 2.** Redux's row is `22 00 55 21 55 22 00 0F 00 22` against stock's
  `22 00 18 21 18 22 00 18 00 22`, so bombs are at columns 1 and 6, not 1, 6 and 8, and
  `drops.py:51`'s comment is false there. Measured, actionable, and **not touched** - it changes
  what the planner steers for, which needs an emulator to re-verify.
- **~450 hardcoded sites** (HANDOVER §5.6). A week of mechanical work; ~30 need measurement.
- **`Profile.unverified_reason()`** is still uncalled by production. Check 1 of
  `test_geometry_fallback.py` keeps that as a DEFECT rather than dropping the assert.
- **CI.** Still none. Still a question HANDOVER §8.3 has not answered.

## What the next attempt needs

1. **`PLAY_TOP` on Redux**: one walk. Read Link's y standing on the first room row, take `% 8`, and
   if it is not 5 the derivation is now wrong in one named place rather than four.
2. **Walk Redux's overworld** into `knowledge/rooms_redux.json`, stamped with Redux's md5. Then
   `check()` against *that*, and whatever number comes out is the baseline. **Do not chase 98.**
3. **`entrance_spots` keyed on the square code** (`journal/50`): the only total finding left, and
   the fix is smaller than the diagnosis.
4. **`drops.py`'s row 2 per cartridge**, verified with an emulator.
5. **`GEOMETRY` as a semantics layer**, not a bag of offsets: tile-id sets, the `CLOSED`/`SPECIAL`
   tables, the maze room ids. `journal/50` says this is "the real work" and this phase moved the
   offsets, not the meanings.
6. **`ZELDA_SH_DRY_RUN` for the run tree**: `run_until.sh`, `restart_run.sh` and the root scripts
   have the same "documented command broken, number key works" shape. Only `zelda.sh` is guarded.
7. **`knowledge/ow_legs.json`, `segment_list.txt`, the 582 `states/*.State`** are all recorded off
   stock and all unstamped. `tiles.json` and `rooms.json` are stamped; the rest are not.
8. **Whether `magician-nes` should be pointed at its own BizHawk.** It shares this harness's
   `BizHawk-2.11.1-win-x64`, launches from a systemd user unit, and took a 136,526-frame replay down
   with it. Two projects, one emulator directory, and no lock either of them takes. This is
   `FINDINGS` §3.2's shape one level up.

**The rule left behind.** *Derive it, or say which number you measured.* The lattice was a constant
that turned out to be arithmetic; the "phase 3" hypothesis was arithmetic that was never done; the
11,188/11,240 correction was right about a dependency and silent about which case it held. Two of
the three cost an hour each, and in all three the fix was to write down what the number is a
function of - or, when it is a measurement, to say so where someone else will read it.
