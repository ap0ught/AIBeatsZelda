# The Dragon Run

`runs/gleeok_dragon/` — route 5, from power-on, **60,589 frames** (16m49s), **161 segments**,
work-RAM SHA-1 `575771d9bd7ca936b157d6c6f5d9ae43aa5e9331`.

The facts live in [`VERIFICATION.txt`](VERIFICATION.txt). This is the story behind them, and
where the two disagree, `VERIFICATION.txt` is right.

---

## The mission

The dragon was not the assignment. The assignment was a head.

Gleeok is a four-headed dragon who sits in Level 4, and in the base game he is optional — a
mini-boss on the direct road north, and the walkthroughs advise you to walk past him. Route 5
deliberately does not: **it goes to Gleeok before it goes to Level 1.** Kill the dragon, take
his head off the floor of the room he died in, and carry it home.

Home is the sword cave. Not the graveyard, not the starting screen — the cave on `0x0A` where
the White Sword was lying when this run found it. The head goes back to the place the sword came
from.

Then, one segment later, the route tries to sail a raft from inside a cave, and the run stops.
That is the ending. It is not a tragedy; it is a bug in the segment after the story, and
[FINDINGS.md §14](../../FINDINGS.md) has the fix.

## Five defeats

Gleeok was the first thing the bot could not do.

His body and neck cannot be hurt with a sword at all — only his heads, and he grows more of them.
Journal 13 is called *"Level 4, and hitting a wall called Gleeok"*. Journal 14 says he beat it five
different ways, and the arithmetic was the same every time: two heads, a heart container, and
somewhere in that sequence a mistake the planner could not see. Nothing crashed. The bot simply
never got to a fifth hit.

The White Sword was the answer, and it was a strange one. Journal 15: *"The White Sword turned
Gleeok from sixteen hits into eight, and that was the whole fight."* Sixteen to eight is not a
better fighter. It is a different number of decisions, and eight decisions is a search that
finishes.

## The heart that was leaking

The sword had to be taken first, and for a long time it could not be.

One segment stood between the run and the sword: `ws_2a`, a crossing of screen `0x29` that has
four type-`$10` monsters on it. The plain crossing paid a heart for it **every single time**. That
was the last heart leak before the refill, and it decided everything downstream — it was the
difference between standing on the White Sword's screen at **4.0/5 hearts** and at 3.5/4.

And at 4.0/5, on that screen, the Blue Lynel kills Link in two hits. The run took the sword
**0 times in 300+ attempts**.

The fix was one segment, and it is the kind of change this project only makes with a measurement
attached. `make_cross_policy` gave way to `make_lareach_policy` — same crossing, but the planner
now knows what a heart is worth. Five seeds a side, on this run's own bookmark:

| policy | frames | hearts |
|---|---|---|
| `make_cross_policy` | 359 323 374 365 323 | 2.5 (5 of 5) |
| `make_lareach_policy` | 310 312 353 315 310 | **3.5 (5 of 5)** |

Faster on all five seeds **and** a heart better on all five. Five seeds cannot rank two close
things; they can rank a heart, and a heart was not close.

The dragon fell at **f43620**, segment 101 of 161. The head came off the floor at **f43830**.

## The way home that did not exist

This is the part worth telling.

The run had a route home: 31 screen transitions, planned by the router, correct on paper. Link
was not on the paper. `warp_L4` leaves him in room `0x45` — the Level 4 island, which is where
the raft put him on the way *in*. The router was asked the only question worth asking rather than
the one it was expecting:

```
dijkstra((0x03, 128, 141)) -> 0x0A    7,779 frames, 31 crossings
dijkstra((0x45, 128, 125)) -> 0x0A    NO PATH
```

**No path.** And the run proved it sixty times over, every attempt identical, before giving up:

```
fail: no path to the Right edge from (128,125) @ room 45 L0
RuntimeError: segment rv_leg_1 failed at frame 45,413
```

The reason is a hole in the map rather than in the route. `0x45`'s only walkable edge is its
south one, and the river between the banks is water. The router has no raft edge at all — `RAFT`
is *defined* in `owroute.py` and never used in `neighbors()` — so all it can see is a wall.

So the way home became the way out, reversed. **51 crossings, not 31:** ride the dock in `0x45`
back to `0x55`, nineteen crossings to `0x03`, then the original thirty-one, which had never been
wrong. The raft is in the route because the map did not have it.

## Revenge

Fifty crossings of home, and something was waiting.

Screen `0x0A` is the White Sword's screen. The Blue Lynel on it kills Link in two hits at the
heart count this run used to arrive at, and the run had to cross that screen fifty times carrying
a dragon's head it could not put down. The segment is named, in the route's own source, for what
it is:

```
revenge — the Blue Lynel in 0x0A dead, after 50 crossings home
```

The route gives it no comment at all — just the name and the two Lynel type bytes:

```python
S.append(("revenge", lambda nav: make_lafight_policy(nav, types=(0x01, 0x02)),
          lynel_dead, 600))
```

`VERIFICATION.txt` reads it back as *"the Blue Lynel in 0x0A dead, after 50 crossings home."* It
died at **f60251**, segment 160 of 161. Three hundred and thirty-eight frames later the run walked
into the sword cave.

## The delivery

`x = 120`. That number is not a round number someone chose.

`cave_item_policy` calls `remember_spot` the moment the White Sword is taken, and the head is
delivered to whatever x that recorded — the pixel the sword was actually read from out of the
object table on the day it was found. The head goes where the sword was because it is the same
measured place.

And the delivery is checked in **RAM**, not by a harness flag: inside the cave, mode `$0B`,
submode 0, on the item row, on that x. No note this harness writes can make that true. That is
the only reason to believe it — a success test a flag can satisfy is a note in disguise.

This was not always a delivery. The segment used to be a burn-the-cave policy with a success test
of `room == 0x0A` — true the instant Link crossed the screen edge. It had never burned anything,
never entered the cave and never delivered anything, and the run walked thirty-one screens to skip
a no-op. `zelda/head.py` does the walk for real instead: into the cave, down the corridor, out to
the item row, up under the measured x.

**f60589.** Segment 161 of 161. Six of seven hearts, 48 rupees, White Sword in hand, dragon's head
on the floor of the sword cave.

---

## What this run is not

- **It is not the game beaten.** It stops one segment after the delivery, on `l2_sail`, because
  `dock_policy` wants a dock and Link is standing inside a cave. Sixty attempts of
  `fail: no dock on this screen @ room 0A L0`.
- **It is not the fastest line through those rooms.** 75 of its 161 segments were banked under
  `ACCEPT_AFTER` — eight attempts without improvement — and written to `logs/flagged.json`
  unpolished. These are the frames the run found, not the frames that exist.
- **There is no head in the cartridge.** No head item, no carry animation, no code path in `Z_01`
  or `Z_04` that would know what to do with one. Nothing slows Link down while he carries it.
  So "carrying the head" is not a flag that gets set and cleared — it is **derived** from where
  the run is in its own segment list, which is why a crashed attempt or a resumed run cannot leave
  a "carrying the head" on the screen for a Link who is not. `zelda/head.py` says this at the top
  and means it.
- **`gleeok_dead` reads False at the end, and that is not a failure.** `$034D` is set per room
  when that room is finished. The run ends in a cave, where it reads `$00`.
- **It cost about 5h38m of wall clock** over 16 wrapper restarts — the archived log
  `logs/archive/gleeok_pre_dragon_20261002_014549/gleeok_run8.log` spans 10:49:14 to 16:27:17 on
  its own attempt timestamps, and the run carried on past that log before it stopped. An estimate
  that predicted ~127 segments got **161**, because `revenge` and the leg out of the sword cave
  were not in it. Read the estimate's optimistic column as optimistic.

## Replaying it

There is no `zelda.sh` key for this run — `zelda.sh verify` hardcodes run6's fingerprint and
`watch_run.py` hardcodes `runs/run6/inputs.txt`. This is the command, and it is the same shape
`zelda.sh:145-148` uses for the other run:

```sh
python3 -u -c '
from pathlib import Path
from zelda import replay
WANT = "575771d9bd7ca936b157d6c6f5d9ae43aa5e9331"
_, fp = replay.verify(Path("runs/gleeok_dragon/inputs.txt"), WANT)
raise SystemExit(0 if fp == WANT else 1)
'
```

About 3m35s. It refuses to run at all against a cartridge that is not md5
`614fb3085826e62f3be3a3fe0b931689`, which is the point: a fingerprint means nothing without the
bytes it came from.

Last checked 2026-10-02, twice — once in the working tree, and once in a fresh `git clone` of it
at `febdeb4` with only `roms/*.nes` and `ZELDA_BIZHAWK_DIR` supplied from outside. Both:

```
replayed 60589 frames -> f60589 mode=0b/00 L0 room=0a pos=(120,141) dir=8 hp=6.0/7 rup=48 sword=2 lag=10947
  ram sha1 575771d9bd7ca936b157d6c6f5d9ae43aa5e9331
  MATCH
```
