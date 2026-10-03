# HANDOVER

Written 2026-10-02 immediately before an opencode upgrade, so that the next session starts from
facts rather than from this conversation. Everything below is either committed at the stated HEAD
or was measured during the session that wrote this.

**Repo:** `/home/cmayfield/code/games/aibeatszelda/src` (this directory is the git root; its
parent is not a repository).
**HEAD at handover:** `8b63062` — *"one command for the suite, and the tests for what a second
cartridge breaks"*.

---

## 1. Verify this first, before anything else

The upgrade may have changed the environment. Sixty seconds, and it tells you whether you are
starting from the world this document describes.

```sh
cd /home/cmayfield/code/games/aibeatszelda/src

# 1. the suite — one command, should read "collected 23 passed 23 failed 0"
python3 testing/run_all.py

# 2. the generated-doc gate the pre-commit hook runs
python3 testing/make_doc.py --check --all        # expect: 0 drifted

# 3. the cartridge, and the gate that refuses anything else
md5sum roms/*.nes                                 # expect: 614fb3085826e62f3be3a3fe0b931689

# 4. the harness prerequisites (see §7 if any of these is wrong)
python3 --version                                 # 3.14.7
mono --version | head -1                          # 6.12.0
echo "DISPLAY=${DISPLAY:-unset}"                  # :0
ldconfig -p | grep -c libgtk-x11-2.0.so.0          # 1  — gtk2 is MANDATORY, see §7
ls -la ../BizHawk-2.11.1-win-x64/Lua/socket/core.so   # must exist; it is a hand-built .so
```

`ZELDA_RECORD=0` before anything that launches the emulator. It is exported by `zelda.sh`; a bare
`python3` invocation does not get it for free.

**Git state:** clean except four tracked log files (`logs/replay.log`, `logs/replay.prev.log`,
`logs/smoke.log`, `logs/smoke.prev.log`) modified by the verification replays described in §4, and
one untracked `shots/inputs_replay.png`. Nothing of substance is uncommitted. `journal/50` and all
eight new test files are committed. **No stray EmuHawk processes.**

---

## 2. Where the project is

Phase signoff is done. The test suite went from **3 files / 56 checks** at the start of the phase to
**23 files / 1,399 bare asserts + 11 unittest methods**, all emulator-free, zero skips, one command.
The dragon run is committed, verified twice including from a clean clone, and has a written account
of itself.

**The next phase is: run the same engine on The Legend of Zelda Redux.** It is not started, and
`journal/50-the-knowledge-base-is-the-stale-part.md` (539 lines) is the full write-up of what was
found. Read that before planning anything.

The single most important thing in it, and the reason this phase did not simply proceed:

> **The overworld knowledge base is the stale part, not the decoder.** `owmap.check()` returns 98/98
> on stock and **53/98 on Redux**, because `knowledge/rooms.json` was recorded by walking *stock's*
> overworld. Chasing 98/98 on Redux against that file would burn days and end in a false negative.

---

## 3. The premise that was wrong, and what replaced it

The plan was "attach the enhanced IPS and replay the dragon run against it."

**Zelda Redux has no IPS.** It ships 6502 assembly assembled with `asar`; upstream commit `e3d0cd1`
is *"Remove IPS patch in favour of BPS to avoid base ROM issues"*. `testing/patch_rom_ips.py` and
`testing/ips_decode.py` are the wrong tools for it. Those tools are now thoroughly tested anyway —
that work stands, it just is not on this path.

**The PRG1 port is already done**, by a previous session. `journal/50` has the details; the short
version: the whole port was a **two-byte change** in `code/music/dungeon_music.asm`, found by
bisecting a 37-file include list. The built artefact exists:

```
/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes
md5 1334799bc86881f14d2d19f178af2600    131,088 bytes    mapper 2 (UxROM)
```

READ-ONLY. Never write to that tree; never copy a ROM into this repo (`*.nes` is gitignored for a
reason).

---

## 4. What was verified, and how

**The dragon run replays from power-on to its recorded fingerprint. Twice.**

| | frames | result | wall |
|---|---|---|---|
| working tree | 60,589 | `MATCH` `575771d9bd7ca936b157d6c6f5d9ae43aa5e9331` | 3m34s |
| **fresh `git clone`** of `febdeb4` | 60,589 | `MATCH` `575771d9…` | 4m23s |

The clean-checkout run is the one that carries the claim: 2,790 tracked files, supplied only with
`roms/*.nes` and `ZELDA_BIZHAWK_DIR` from outside. No `states/`, no `logs/`, no `knowledge/` from
the working tree. **The committed tree reproduces the run on its own.**

There is **no `zelda.sh` key for the dragon run** — `zelda.sh verify` hardcodes run6's fingerprint
and `watch_run.py` hardcodes `runs/run6/inputs.txt`. The working command is in
`runs/gleeok_dragon/DRAGON-RUN.md`. Adding a key is a small, worthwhile task.

---

## 5. Blockers for the next phase, in the order they should be dealt with

### Do these first — all emulator-free, all cheap

1. **`zelda/owroute.py` is not cartridge-keyed, and that is measured, not suspected.**
   `owroute.py:32` `@lru_cache(maxsize=1) _kb()` and `:49` `@lru_cache(maxsize=None) free(room,
   ladder)` carry **no cartridge in the key**. `test_owroute_cartridge.py` shows all 128 overworld
   screens answering a Redux question from stock's entry, **41 of them the wrong walkability set**,
   and with the stepladder 9 of 120 sampled legs costing up to **1,606 frames more** than they
   should. `owmap.py:86,108` are correctly `@_profile.keyed_cache`; `owroute.py` was never migrated.
   *Fixing the key is necessary and not sufficient* — `knowledge/tiles.json` carries no cartridge
   stamp, so `walkable_tile()` classifies all 256 tile ids identically under both ROMs.

2. **Add the Redux row to `zelda/profile.py`'s `GEOMETRY`.** All seven `Geometry` offsets are already
   correct for Redux (verified against upstream `%org` directives), so this is **a no-op on the
   decode**. Its value is that `Profile.matched` flips to `True` and the `UNRECOGNISED, stock
   geometry` note stops firing on every Redux run.

3. **Give `owmap.check()` a gate.** It only prints; one flipped byte at `$19D0F` gives 49/98 and
   11,240 wrong cells with **exit 0**, and `diffs[:20]` hides 29 of the 49. Make it print
   `profile.describe()` (it does not today) and exit non-zero **for stock only**.

4. **`owroute.py:29` `YS = range(61,222,8)` is hardcoded to y ≡ 5 (mod 8).** Redux's start y is 51,
   **≡ 3**. `overworld.set_phase()` derives the phase at runtime; `owroute.YS` does not, so the whole
   router lattice is wrong on Redux.

### Needs a measurement or a decision

5. **Four RAM encodings changed even though no address moved.** Grepping all 651 `%org` sites in the
   Redux source: 95 work-RAM addresses named, 20 of them `ram.py` addresses, **every one at the
   stock address, zero relocations**. But:
   - **`RUPEES = $066D` is DEAD on Redux** — the 999-rupee hack splits the count into `$067A` +
     `$067B`. **24 literal reads**, and `route5.py:114`'s predicate can never be true, so the `$100`
     cave segments never succeed.
   - **`MAX_BOMBS = $067C` range 8 → 10.** 4 reads.
   - **`ARROWS = $0659` is now a pure type byte**; the count moved to `$0677`. `pickups.py:114`
     already modelled `$0659` as 3-state with 0 = none — now unreachable.
   - **Enemy drop table, 9/58 bytes.** Redux row 2 is `22 00 18 21 0F 22 00 55 22 00` — bombs at
     columns **1 and 6 only**, not 1, 6 and 8. `drops.py:48-50`'s comment is false on Redux and
     `drops.py:111` steers for a column that no longer yields bombs.

6. **The scale of "move all hardcoded values into variables" is ~480 sites, and only ~30 need
   re-measuring.** ~350 are pure transcription. Full breakdown is `journal/50` §5. Good news:
   `fullgame.py:1515-1545` already holds 7 named leg tables (87 directions + 87 screen ids) and
   `route_planner.py:25-37` holds `P`, 43 named `(screen,x,y)` triples — those are **already data**.
   `zelda/segments.py` and `zelda/head.py` are clean and are the pattern to copy.

7. **The milestone is not 98/98.** It is: a Redux `GEOMETRY` row, `matched=True`, then **walk Redux
   once** to produce `knowledge/rooms_redux.json`, and re-run `check()` against *that*. Whatever
   number comes out is the new baseline.

---

## 6. Findings in this project's own code — reported, deliberately NOT fixed

Every one of these was found by a test that was made to prove it could fail. None was touched,
because the testing work does not edit production code. All are pinned by tests now, so a future
fix shows up as a *failing* test with a message naming what to re-measure.

| | where | what |
|---|---|---|
| F1 | `owroute.py:49-50` | `free()` has no cartridge in its cache key. See blocker 1. |
| F2 | `owroute.py:32-35` | `_kb()` reads a `knowledge/tiles.json` with no cartridge stamp. Not fixable by adding a key. |
| F3 | `runner.py:689,711` | `finish()` verifies a run **against itself** — the fingerprint it just took is the expectation it hands back. Self-consistency, which is real; but the constant in `runs/gleeok_dragon/VERIFICATION.txt` is read by nothing. |
| F4 | `emulator.py:33`, `:223`, `replay.py:7`, `bk2.py:9` | `ROM` is captured **at import**. `profile.selected_path()` re-reads `ZELDA_ROM` every call, so once the env var is set after import, `profile` follows it and these four do not. |
| F5 | `runner.py:294` vs `:318-322` | `resume()` does not guard its JSON parse; `latest_checkpoint()` does. Reachable from `fullgame.py:3109-3113`'s `--from NAME`. |
| F6 | `owroute.py:58-59`, `:40-41` | Two provably dead branches. `y + 19 > 64 + 176` is False for every y because `YS` maxes at 221. The water guard changes no tile id. |
| F7 | `search.py:697-698` | The `>= 700` widening is masked by the `>= 500` floor at the default `FIGHT_PATIENCE=1.0` — 0 of 37 patiences change. Also `max(1.0, 0.35*c)` at `:694` is dead (c ≥ 3). |
| F8 | `runner.py:666` | The post-trim divergence check **cannot fire on the path it appears to guard** — after a cut, MAIN is on the same frame the loop already confirmed. The trim is not protected against being cut short by this line. |
| F10 | `testing/test_make_doc.py:90` | Asserts an accident: a clean tree makes it red, any untracked file makes it green. Commit all of `testing/` and it goes red again. |
| — | `testing/ips_decode.py:9` | Docstring puts the IPS truncate field **before** `EOF`; the format puts it **after**. The code is right, the prose is wrong. A patch authored to the documented layout is silently misparsed end-to-end with exit 0 and a right-sized ROM. Not on the Redux path any more, but it will bite whoever writes the next patcher. |
| — | `zelda1-redux/PRG1-PORT.md:8` | Claims "identical iNES header". Two padding bytes (`0x0B`, `0x0F`) differ. Harmless — both are in the 8–15 padding region and mapper/battery/mirroring are identical. |

**Worth knowing:** `knowledge/rerun_findings.json:103` says a `resume()` returning `None`
"overwrites fullgame.inputs.txt with a zero-frame run". **That is no longer true of this tree** —
`fullgame.py:3089-3092` and `:3112-3114` both check and refuse. The mechanism the old bug needed is
still live and is tested: a refusal leaves MAIN's log at power-on, so a caller ignoring the `None`
*would* write an empty log.

---

## 7. Environment, and the traps that cost the most time

Driven from Linux against the **Windows** BizHawk build under Mono. Full detail in
`skills/oc-bizhawk-nes-harness/SKILL.md` — read it before debugging anything that looks like an
emulator fault.

- **gtk2 is mandatory.** Without `libgtk-x11-2.0.so.0`, Mono's WinForms falls back to a built-in X11
  driver and throws `BadMatch` ~30 s into play. **The process does not exit** — the window stays up
  and the bridge simply stops being serviced, which is indistinguishable from a crash. The only clue
  is a startup line about a missing `LD_LIBRARY_PATH`.
- **`Lua/socket/core.so` is hand-built** (LuaSocket sources compiled against lua5.4 headers, linked
  **without** `-llua54` so its undefined `lua_*` symbols bind to NLua's runtime). It is a build
  artefact, not in git. If it is missing the script dies on `require('socket.core')` and the harness
  waits out its full connect timeout for a peer that will never arrive.
- **`ZELDA_RECORD=0` always.** BizHawk's ffmpeg writer never reaches the Lua bridge under Mono.
- **An emulator nobody is stepping does not repaint.** `bridge.lua` blocks on `conn:receive`, and
  `hud()` is called from the `step` handler. A black window between segments is **normal** and says
  nothing about the run. Do not infer a theory from an idle emulator's pixels — that is
  `journal/49`'s whole rule.
- **i3 config and the Xephyr command line are in the repo now** (`README.md`, `SETUP-LINUX.md`) but
  the i3 config itself is not. Never resize a BizHawk window; float and move instead.
- **`replay.verify()` refuses an unverified cartridge with exit 1 — but only when
  `expected_fp` is passed.** With `expected_fp=None` the gate cannot fire. And
  `ZELDA_ALLOW_UNVERIFIED_ROM=1` disables it, after which `verify()` prints `MISMATCH` and **exits
  0**. That is `journal/47`'s failure one env var away. `run_until.sh` also classifies that exit 1
  as "died silently" and restarts three times.

---

## 8. Open questions for the user

1. **Is the next phase still "Redux", or has the priority moved?** The five Phase-0 items in §5 need
   no emulator and roughly two hours. That is the obvious place to start regardless.
2. **`knowledge/tiles.json` needs a cartridge stamp.** Either per-md5 files, or an md5 key inside.
   This is a data-format decision with no obvious right answer, and it blocks F2 properly.
3. **Should `owmap.check()` gate in CI?** There is still **no CI and no `.github`** — only a
   pre-commit hook for generated docs, and now `testing/run_all.py` for the suite. The hook requires
   a manual `git config core.hooksPath .githooks` per clone, so a fresh clone has no doc check at
   all. Whether that belongs in CI is a standing question this project has not answered.
4. **`test_make_doc.py` will go red** the moment all of `testing/` is committed (F10). Worth fixing
   before it becomes a nuisance.

---

## 9. Conventions, if you are new to the tree

- **Journal discipline.** `journal/NN-kebab-slug.md`, numbered, written during the work rather than
  reconstructed. `journal/50` is the current one. `skills/oc-run-journal/SKILL.md` has the structure:
  setup facts, blockers in dependency order, dated log, per-blocker detail, a
  working/not-working/deliberately-not-done table, and a numbered "what the next attempt needs".
- **Commit messages** are lowercase, one line, and say *why* — e.g. *"a test that could not fail
  stops being the evidence for the thing it claims"*. Read `git log --oneline -20` for the voice.
- **Tests are flat module-level scripts with bare `assert`.** No pytest, no unittest (except
  `test_profile.py`). A failed assert raises and the interpreter exits 1; there is no exit-code code
  anywhere. Every check prints the number it established, and every file's docstring carries a
  **"WHAT IT DOES NOT CLAIM"** section.
- **Every new test must prove it can fail.** Break the behaviour in a copy under `/tmp/opencode/`,
  show the failure, restore. **Purge `__pycache__` before every run** — a same-length byte change
  leaves a stale `.pyc` Python considers valid, and it will make a correct break look like it passed.
  Two dead assertions have already shipped here by skipping this step.
- **Never skip or xfail to reach green.** A permanently red test gets skipped, which is the failure
  this project keeps paying for. When a known shortfall is real, pin the current number and name the
  work list — `test_owmap_conformance.py` pins Redux's 53/98 and prints all 45 failing screens, and
  that is the model.
- **`testing/*.md` is generated.** `python3 testing/make_doc.py --force --all`, then
  `--check --all`. Use `--all`: the generator asks git which scripts are tracked and **silently skips
  untracked ones** otherwise.
- **`*.nes` is gitignored and must stay that way.** The path is part of the interface; the bytes are
  not.
