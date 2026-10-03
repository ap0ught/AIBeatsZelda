# 50 - The knowledge base is the stale part

2026-10-02

**Cartridges.** Two, and this entry is about the second one.

| | path | md5 | bytes |
|---|---|---|---|
| stock | `roms/Legend of Zelda, The (USA) (Rev 1).nes` | `614fb3085826e62f3be3a3fe0b931689` | 131,088 |
| Redux | `/home/cmayfield/code/games/zelda1-redux/out/Zelda1_Redux_prg1.nes` | `1334799bc86881f14d2d19f178af2600` | 131,088 |

**Goal.** Run the dragon run against the ROM with the enhanced IPS attached. The IPS turned out not
to exist, the port had already been done, and the number that decides what the next phase is turns
out to be **53 of 98, not 98 of 98** — a measurement that looks like a decoder failure and is not
one. Almost everything else in this entry is that, unwound.

## There is no IPS. The hack is 6502 source.

The premise was wrong on the first try. `ap0ught/The-Legend-of-Zelda-Redux` does not ship a ROM
patch to apply; it ships 78 `.asm` files that asar assembles over a base cartridge. Upstream commit
`e3d0cd1`, 2026-07-24, is literally *"Remove IPS patch in favour of BPS to avoid base ROM issues"*.
A `patches/Zelda1_Redux.bps` (16,248 bytes) and `bin/flips` are still in the tree, so the BPS path is
walkable — but the working path is `./bin/asar --no-title-check --fix-checksum=off code/main.asm
out/...`, asar 2.0.0pre.

So `testing/patch_rom_ips.py` and `testing/ips_decode.py` are the wrong tools for this hack
entirely. They are not wasted — both are tracked, both have generated docs, and
`testing/test_ips_patch.py` is a thorough suite for them — they are just not on this path. Do not
reach for them here.

## The port was already done

`/home/cmayfield/code/games/zelda1-redux` carries an untracked `PRG1-PORT.md` (mtime 2026-09-26
17:59) recording a **completed** PRG0→PRG1 port. Redux ships PRG0 base; the harness runs PRG1
(No-Intro USA Rev 1). `git status` there is two modified files, `code/main.asm` and
`code/music/dungeon_music.asm`, and the entire port is a **two-byte change** in the second of them
(`.noise_allow: jmp $9E9C` → `$9E9D`, `.noise_mute: jmp $9ED3` → `$9ECF`), found by bisecting the
37-file include list because `main.asm` warns include order is load-bearing. 35 of 37 includes are
clean.

`rom/Legend of Zelda, The (USA).nes` in that checkout **is** the PRG1 dump — `md5sum` returns
`614fb3085826e62f3be3a3fe0b931689`, the same bytes as `roms/`.

**`PRG1-PORT.md:8` says "identical iNES header" and that is false.** Read the sixteen bytes:

```
stock  4E 45 53 1A 08 00 12 08 00 00 70 07 00 00 00 01
redux  4E 45 53 1A 08 00 12 08 00 00 70 09 00 00 00 00
                                   ^^          ^^  byte 11 and byte 15
```

Byte 11 goes `$07`→`$09` and byte 15 `$01`→`$00`. Both sit in the 8–15 padding region, so nothing
about loading changes — the claim that matters is right — but "identical" is not. It is the kind of
small overclaim this project bothers to correct, which is why it is worth a line here rather than a
shrug. Everything else in those notes is good, and `PRG1-PORT.md:112-113` carries the fact that
matters most: **Link's start position is (104,51) on Redux against (112,47) on stock.**

Two upstream defects in the same notes, both re-verified here. `make quick` is broken:
`Makefile:72-73` is `.PHONY: quick` / `quick: prepare apply-patch clean` and there is no `apply-patch`
target anywhere in the file, though `Makefile:4` lists it in `.PHONY`. And `verify-name`
(`Makefile:21-27`) and `verify-sha` (`Makefile:33-43`) are `@if … echo … fi` and `sha1sum` with no
`exit 1` anywhere, so a wrong base ROM prints *"Base ROM checksum is incorrect"* and then builds
anyway. That is FINDINGS §3.3 in a different repository, and it is why an asar build against the
wrong revision exits 0 and tells you nothing.

## What the ROM diff actually says

Measured byte-for-byte, **PRG-relative** — the iNES header stripped, so file offset = PRG + `$10`.
Upstream's own `%org` comments use the *other* convention, `0x10 + (org − $8000) + bank × $4000`,
so `%org($9D0F,6)` is annotated `0x19D1F` where this table says `$19D0F`. Both are the same
address; a diff that compares them will report a spurious 16-byte offset on every table.
`rupee.asm:90` annotates both — `; PRG $0658C, PC 0x0659C` — and `overworld_screens.asm` does not,
which is why the first pass through this material disagreed with itself.

| what | PRG offset | differs | | |
|---|---|---|---|---|
| `ow_col_dir` | `$19D0F` | 32/32 | 100.0% | all 16 column pointers repointed |
| `ow_layouts` | `$15418` | 178/2048 | 8.7% | **52 of 128** descriptors, 178 of 2048 bytes |
| `ow_squares` primary | `$1697C` | 0/56 | 0.0% | |
| `ow_squares` secondary | `$169B4` | 6/64 | 9.4% | the `$04` row and the `$0C` row only |
| `ow_effects` | `$18400` | 9/768 | 1.2% | |
| `armos` | `$10CB2` | 2/14 | 14.3% | |
| `room_tables` | `$18700` | 0/768 | **0.0%** | byte-identical |
| `room_tables_l7_9` | `$18A00` | 0/768 | **0.0%** | byte-identical |
| harm/damage table | `$072CA` | 0/96 | **0.0%** | byte-identical |

Upstream says the same thing in its own comments, which is the check that matters:
`overworld_screens.asm:6` — *"; Change some overworld screens to not be as \"blocky\" by modyfying
the default column definitions some screens have"* — and `:7`, which gives the table's extent as
`$15418` to `$15BD7`.

### The measurement that cost an hour

`room_tables` and `room_tables_l7_9` were first measured as **11.8% different** — 1,939 bytes out of
a 16,384-byte window. Both tables are byte-identical.

The 1,939 is real; the conclusion drawn from it was not. The **maximal** byte-identical run
containing `$18700` is `$18565`–`$19309`, **3,493 bytes**, and a 16,384-byte window that happens to
start at `$18565` necessarily reaches past the end of it. Measuring the 768 bytes the table actually
occupies gives 0/768. *Measure the table, not a window that contains it.* A window is a way of not
knowing what you are measuring, and it produces a confident number either way.

## 53 of 98, and why 98 of 98 is the wrong target

`zelda/owmap.py:check()` decodes every overworld screen the bot has walked and diffs it against
`knowledge/rooms.json`:

```
$ python3 -m zelda.owmap
98 walked overworld screens, 98 decode exactly                                   exit 0

$ ZELDA_ROM=…/Zelda1_Redux_prg1.nes python3 -m zelda.owmap
98 walked overworld screens, 53 decode exactly                                   exit 0
```

**45 screens decode wrongly**, and `check()` prints. `owmap.py:166-167` returns a tuple; `owmap.py:170-174` is the whole of `__main__` and there is no
`sys.exit` in it. `diffs[:20]` at `:173` shows 20 of 45. One flipped byte at `$19D0F` is enough:

```
$ python3 -c "…flip one byte at $19D0F ^ $80 into a copy of the stock ROM…"
$ ZELDA_ROM=/tmp/…/flip.nes python3 -m zelda.owmap
98 walked overworld screens, 49 decode exactly
   77: 440 cells differ, e.g. (r0,c0) seen d8 decoded 8e, …            MODULE EXIT=0
```

49 of 98 and **11,188 wrong cells**, exit 0. That is now `testing/test_owmap_conformance.py`, which
asserts the number rather than the printout.

The 45 split, and the split is what decides the milestone. Patching square `$0C`'s four tiles back
to stock and re-running gives **59/98** — so **6 screens** fail on nothing else. The other **39**
fail because Redux genuinely changed the column streams and half the layout descriptors. (45 = 6 +
39; 98 − 45 = 53.)

> Patching square `$0C` means writing file offsets **`$169F4` and `$169F6`** — PRG `$169E4`/`$169E6`
> plus the 16-byte header. At the PRG offsets without the `+$10` you patch square **`$04`** instead,
> the run still reports 53/98, and the 6-screen split silently evaporates. I made that mistake
> twice while verifying this entry. It is the third instance of the header trap in this file.

- The 6: upstream changed square `$0C` from `F3 24 F3 24` to `54 24 56 24` at `$169E4`/`$169E6`,
  and `overworld_screens.asm:942` says why — *"; Modified to make Cave Entrances rounded instead of
  blocky"*. **The decoder is correct. The expectation is stale.**
- The 39: 52 of the 128 layout descriptors differ, and 36 of the 93 uids the walked screens actually
  reach. Upstream's comment at `:6` is the reason. **Also not a decoder defect.**

So: **`check()` returning 98/98 on Redux is not an achievable milestone.** The oracle is the stale
part, and chasing it burns days to arrive at a false negative — a session that fixed the decoder
until it agreed with a knowledge base recorded off a different overworld. The real milestone needs a
Redux walk to write `knowledge/rooms_redux.json` first, and until then 53/98 *is* the correct
answer. `testing/test_owmap_conformance.py:128` pins `REDUX_EXACT = 53` and says so in its own
docstring; `ZELDA_REQUIRE_REDUX=1` (`:489`) makes the absence of the cartridge a hard failure for a
machine. The 45 are pinned individually — `:120-128` is a dict of uid → differing cells, summing
to `REDUX_DIFF_CELLS = 842` at `:129` — and the comment above it is a work list for whoever lands
the geometry row: *"when the Redux geometry row lands, every one of these numbers changes and this
assert fires, printing which ones."*

## The geometry offsets were never the problem

Verified against upstream's own placement directives: `overworld_screens.asm:20` `%org($9D0F,6)` is
`ow_col_dir`, `:44` `%org($9418,5)` is `ow_layouts`, `:897` `%org($A97C,5)` is `ow_squares`. Nothing
in the tree orgs into the fixed bank's `$18700`–`$18D00` — the sites that look like they do
(`code/optional/Key_Items_depend_on_Enemies.asm`, `RearrangedBosses.asm`) are all `,6`, which is a
banked window and a different part of the cartridge entirely. 635 active `%org` directives in all
(651 counting the 16 commented out).

`_column()` (`owmap.py:62-83`) *follows* the pointers rather than assuming them — `:65` builds a
16-entry pointer table out of `ow_col_dir` and `:66` resolves through it — which is why a
100%-different pointer table still decodes correctly. **Adding a Redux row to `GEOMETRY` is a no-op
on the decode.** Its value is that `Profile.matched` flips to `True` and the
`UNRECOGNISED, stock geometry` note stops firing in `describe()`.

What is missing is not an offset. It is a **semantics layer** `Geometry` was never asked to hold:
tile-id sets, the `CLOSED`/`SPECIAL` code tables, the maze room ids, and the y-lattice phase. Those
are per-cartridge facts sitting in module-level constants, and they are the real work.

## RAM: nothing moved, and three of the four changes were already handled

Grepping every `$xxxx` operand across `code/**/*.asm` with comments stripped — 734 distinct operands
in all — gives **91** distinct work-RAM addresses in `$0100`–`$07FF` (76 of them in the narrower
`$0300`–`$07FF` window that holds the game's named variables). **16** of those 91 are also named in
`zelda/ram.py`, and **every one is at the stock address. Zero relocations.** 18 of `ram.py`'s 34
names are never mentioned by Redux at all, which is expected — the game reads them and Redux does
not care.

That join needs the two sides normalised first, and getting it wrong is the third time this entry
hit the same trap: `ram.py` writes `0x66D` and the asm writes `$066D`, so a naive set comparison
returns **overlap 0** and concludes the two files have nothing in common. The other two are the
16-byte header and the 4-digit-vs-3-digit bank arithmetic above. *Compare addresses after
normalising the spelling, or the comparison answers a question nobody asked.*

Four things changed underneath, and this is where the audit was wrong twice.

| what | change | blast radius |
|---|---|---|
| `$0677` is new | the arrow **count**; `$0659` keeps the type | **none** — no production site reads `$0677` |
| `$067A`/`$067B` are new | rupee tens and hundreds, for a 999-rupee counter | one encoding change, see below |
| `$067C` cap 8→10 | `bombs.asm:5` and `:8` `lda #$0A`, `:14` `adc #$0A` | **none** — all 4 sites read the live byte |
| enemy drop rows | `$55` = ARROW added to all four rows | `drops.py`, see below |

**The RAM map is the authority on what is free, and `zelda/ram.py` is not.** `others/RamMap
LegendOfZelda.txt` in the Redux checkout records `$0677`–`$067B` as `Free??` and `$067D`/`$067E` as
*"Number of rupees to add"* / *"Number of rupees to subtract"* — so those two are **not** new Redux
addresses, they are the stock game's own buffers, reused (`rupee.asm:108` and `:137` call them
`CounterBuffer`). `$067F` is `?? Screen State` and the whole `$0700`–`$07FF` page is recorded as
`700-800??`, which is where `$06FF` and `$07FF` land. The three bytes that are genuinely new —
`$0677`, `$067A`, `$067B` — are all in stock-free space, and that is the conclusion worth keeping.

### `$066D` is not dead, and this cost the most to unlearn

The claim going in was that `RUPEES = $066D` is dead on Redux, that the 999-rupee hack splits the
count into `$067A` + `$067B`, and that therefore **24 literal `$066D` reads can never be true** and
every `$100` cave segment fails its predicate forever.

It is wrong, and `code/gameplay/rupee.asm` says so three times:

```
:97   ; $066D - Rupee hex
:218  ; For example, 100 rupees would produce $066D=$A0 (160) instead of $64 (100), letting you
      ; buy 160-rupee items with only 100 rupees.        <- the upstream FIX comment
:244  sta $066D
:247  sta $066D
:255  sta $066D
```

`GenerateHexValue` regenerates `$066D` from `$067A`/`$067B` through `TrueTableHex10`,
because — in Redux's own words at `:94` — *"Also, we need to count in hex too since stores would
need way more work otherwise."* The shops compare against `$066D`, so a decimal-only counter would
mean rewriting them. `$066D` is **derived** on Redux, not dead, and all 24 `emu.byte(0x66D)` sites
(`fullgame.py` ×20, `route5.py:114` and `:348`,
`route4.py:71` and `:135`) still read a meaningful number.

What survives, and it is worth having: a single byte cannot express the range Redux adds. 100 rupees
is `$64` in both, 256 rupees is `$00` in both, and Redux's `$067A`/`$067B` pair is where the
100–999 range lives while `$066D` keeps only the low byte. **Where the harness's arithmetic and
Redux's decimal shadow actually diverge above 99 rupees is unmeasured**, because it needs an
emulator and a session that walks there.

Two related things that turned out to be already handled, and are recorded here because the audit
predicted damage and there is none:

- `$0659` was **always** a status, not a count — the stock RAM map says `0659 Arrow status $00=None,
  $01=Arrow, $02=Silver Arrow`, and `ram.py:46` already says `a status, not a count`. `pickups.py:114`
  models exactly `{1: "arrow", 2: "silver arrow"}` with no 0. The count is new; nothing read it.
- `$067C` may now hold 10 instead of 8 (the map's own annotation: *"Maximum number of bombs …
  Starts out as $08"*), and all four sites read the live byte —
  `combat.py:1139` and `lookahead.py:751` both guard `max(8, emu.byte(0x67C))`,
  `fullgame.py:2892`/`:2971` use `min(emu.byte(0x67C), …)`. There is nothing to fix.

And one hazard nobody has named: **`code/gameplay/rupee.asm:90-91` and
`code/gameplay/arrows.asm:22-23` both `%org($A58C,1)` and both write `lda $0677`.** They are
byte-identical today so it is harmless, and two files claiming one address is a coin flip that lands
on a silent behaviour change the day they diverge.

### The drop table, located properly

`drops.py:36-42` transcribes four rows and four rates. The rows are at **`$13042`, `$1304C`, `$13056`,
`$13060`** — `$13032` is sixteen bytes *before* the first row, and `$13032`–`$1303B`
(`0A 03 01 12 06 0B 24 30 00 0A`) is byte-identical on both cartridges.

Row 2, the one that matters:

```
stock  22 00 18 21 18 22 00 18 00 22
redux  22 00 55 21 55 22 00 0F 00 22
```

Bombs are `$00`. On stock they are at columns **1, 6 and 8**; on Redux, **1 and 6 only**. So
`drops.py:51-52`'s comment — *"Bombs occur three times in row 2 (columns 1, 6 and 8)"* — is true on
stock and false on Redux, and `drops.py:111` steers for a column that no longer yields bombs. `$55`
is ARROW (`arrows.asm:18`) and it appears in all four rows.

## The one finding that is total rather than partial

`overworld.py:280-287` finds cave doorways by shape:

```python
if cells[r][c] == 0x24 and cells[r - 1][c] == 0xF3:
```

The black tile under a dark arch. Redux replaced that arch, and it did not leave a hole — it moved
the arch. The two square rows, read straight out of both cartridges:

| square | stock | Redux | |
|---|---|---|---|
| `$04` | `98 95 26 26` | `F3 24 F3 24` | was **unused scenery**; now carries the entrance |
| `$0C` | `F3 24 F3 24` | `54 24 56 24` | was the entrance; now rounded |

`overworld_screens.asm:942` gives the reason for `$0C` — *"; Modified to make Cave Entrances rounded
instead of blocky"* — and `:934` annotates `$04` as *"$04, UNUSED, Originally 98 95 26 26.
Repurposed for OW Dungeon/Special entrances"*, which is byte-for-byte what stock still has there.
**The old entrance was not removed; it was relocated to the one row that had been unused.**

Measured over all 128 overworld screens:

| | screens yielding spots | spots | from square |
|---|---|---|---|
| stock | 23 | 48 | all 48 from `$0C` |
| **Redux** | **9** | **20** | all 20 from **`$04`** |
| Redux, square `$0C` forced to stock | 23 | 48 | all 48 from `$0C` |

**28 of 48 entrance spots — 58% — vanish on Redux**, and every single survivor is now keyed to a
different square than the code that looks for. `owroute` uses `entrance_spots` to know where the
cave doors are, so on Redux the router is reasoning about a map with two thirds of its doors missing.
Whether the 20 survivors are *correct* is unmeasured; only their count is.

The fix is not to hardcode `0x54`, and it is not to hardcode `$04` either — the next reorganisation
would break it the same way. It is to stop matching on tile ids at all: key on the square code and
read the tiles out of the table the way `owmap._square_tiles()` already does.

### My own dead end, and the axis order that hid it

The first version of that measurement said **0 of 48** spots came from square `$0C`. It was wrong
and it was wrong *quietly*, which is the part worth recording.

`owmap.squares()` returns **16 columns × 11 squares, column-major** — `owmap.py:88` spells out
*"16 columns x 11 square codes"*, and the consumer at `:112-113` reads `for sx, col in
enumerate(squares(room))` then `for sy, s in enumerate(col)`, so it is `sq[col][row]`.
`owmap.cells()` returns **22 rows × 32 columns, row-major** — its own docstring at `:110` says
`cells[row][col]` over `g = [[0] * 32 for _ in range(22)]` at `:111`. I wrote `sq[row][col]`, with
the guard `0 <= row < 11 and 0 <= col < 16`, which passes for every entrance in the game. Three
screens raised `IndexError` (`sq[1][12]` on a 16×11 tuple); the other 125 returned a clean, entirely
false zero. Two functions in one module returning the same kind of thing in opposite orders, and the
guard I wrote to catch the mistake was the thing that hid it. `sq[col][row]` — all 48.

Same trap next door: `squares(room)` indexes `_tables()[3][room]` at `owmap.py:90` with no range
check, and `_tables()` returns six 128-entry tables, so `squares(0x80)` raises `IndexError` rather
than wrapping. The overworld is **128** screens (`$00`–`$7F`), not 256.

## What is already data

The request was *"move all hardcoded values into variables so we can run redux or stock with the same
engine."* Counted:

| class | sites | needs an emulator to finish? |
|---|---|---|
| A — ROM offsets bypassing `Geometry` | **1** (`overworld.py:489`, `tab = rom()[0x72CA:0x72CA + 0x60]`) + 2 unkeyed caches | no |
| B — measured frame and lattice costs | **17** — `owroute.py:21-26` (6) and `:29`; `route_planner.py:40`, `:41`, `:43`, `:44`; `overworld.py:462`, `:637`, `:638`, `:643`, `:831`; `head.py:126` | **yes** |
| B — inlined screen / room ids | **202** — 96 `.room == 0xNN` and 106 `lane()` room arguments | no |
| B — inlined pixel coordinates | **106** `lane()` fourth arguments (`route5.py:77`, `route4.py:54`: `def lane(name, d, room, at, tries=40)`) plus `route_planner.py:24-38`'s 43 triples | no |
| C — RAM literals | **78 `emu.byte(0xNNN)` sites across 14 distinct addresses**, of which **9 already have a name in `zelda/ram.py`** | no |
| C — changed encodings | 4 families (§RAM above) | **yes** |
| D — stale derived data | `knowledge/rooms.json`, `tiles.json`, `ow_legs.json`, `segment_list.txt`, 582 `states/*.State` | **yes, once** |

**~450 sites, and only about 20 of them need re-measuring.** The RAM number is the surprise and it is
a good one: the codebase already routes almost everything through `ram.*`. Every one of the 24
`$066D` reads is spelled `emu.byte(0x66D)` at 20 sites in `fullgame.py` and 2 each in `route4.py:71`
/`:135` and `route5.py:114`/`:348`, and all 24 of them are in a codebase with a `RUPEES = 0x66D`
constant sitting at `ram.py:65` unused. Then 14 for `$0671 TRIFORCE`, 6 for `$0660 RAFT`, 4 for
`$067C MAX_BOMBS`, 3 for `$066C CLOCK`. The five addresses `ram.py` does *not* name — `$034D`,
`$0445`, `$0522`, `$0523`, `$052A` — are Link's OAM and scroll internals, not inventory, so
`ram.py` being silent on them is not a gap; `ram.py` is an item map, not a memory map. The framing
"all hardcoded values" sounds like an insurmountable sweep. It is a week of mechanical work and two
days of measurement inside it.

And the address that made this row wrong the first time is worth keeping. A scan for `0x7[0-9A-F]{2}`
reported **six `$0720` sites in `youtube/beats.py`** — and every one of them is the `720` in
`1280x720`, the overlay video's frame size, in `youtube/beats.py:9`, `build.py:161`, `build_v3.py:13`,
`cut_overlay.py:1`, `gfx.py:4`. **There is no `$0720`.** A regex that matches a number's digits
without checking what the number is *about* manufactures an address, and then everything built on
top of it inherits the address. That is the same mistake as the 16,384-byte window, one layer up.

Good news worth recording, because it changes what the work *is*: `fullgame.py:1515-1545` already
holds **7 named leg tables — 87 directions and 87 screen ids** (10+11+14+11+7+16+18), and
`route_planner.py:24-38`'s `P` already holds **43 named `(screen, x, y)` triples**. Those are data
already; moving them is a move. `zelda/segments.py` is generic with zero stock coordinates, and
`zelda/head.py` has no ROM offsets and no RAM literals at all — its delivery pixel is derived, not
written down.

### The y-lattice, and it is three sites not one

`owroute.py:29` `YS = range(61, 222, 8)` is hardcoded to **y ≡ 5 (mod 8)**. Redux's start y is 51,
and 51 mod 8 is 3. But the hardcoding is not confined to the router: `overworld.py:462` is
`Y_PHASE = [5]`, and both `overworld.py:831` and `head.py:126` read

```python
set_phase(s.y if s.mode == 9 else 5)     # rooms/overworld: fixed grid; cellars: measured
```

so the overworld phase is **hardcoded**, not derived — only cellars get a measured one. Three sites
assume 5. **Whether Redux's overworld lattice is phase 3 is a hypothesis from the start position and
is unverified**; the start y sits above the playfield and `set_phase` snaps on entry, so the start
coordinate is not by itself evidence about the lattice. It needs one Redux walk.

### Two unkeyed caches — the highest-value single edit

`owroute.py:32-33` `@lru_cache(maxsize=1) def _kb()` and `owroute.py:49-50` `@lru_cache(maxsize=None)
def free(room, ladder)` are **keyed on no cartridge at all**. `profile.py:18-22` and `:195-208`
describe this exact defect for `owmap.py` and ship `keyed_cache` to fix it; `owmap.py:86` and `:108`
are correctly decorated and `owroute.py` **was never migrated**. In one process holding both
cartridges, `owroute.free()` returns stock's walkability for a Redux screen — silently, with no
error. `knowledge/tiles.json` is stock-learned and read into `_kb()` with no cartridge stamp
either.

Fix these before anything else. Without it every measurement in a two-cartridge process is suspect,
including the ones in this entry that were taken in separate processes to avoid it.

## Dead ends, with the measurement that killed each

1. **"There is an IPS to apply."** `git log -1 e3d0cd1` — *"Remove IPS patch in favour of BPS to avoid
   base ROM issues"*. The hack is asar source.
2. **`room_tables` is 11.8% different (1,939/16,384).** The maximal byte-identical run containing
   `$18700` is `$18565`–`$19309`, 3,493 bytes. The table is 0/768. *Do not re-derive a table's
   difference from a window.*
3. **"48 of 128 layout descriptors changed, 2 of the first 8."** 52 of 128 differ and exactly **1**
   of uids 0–7 does. Both sub-figures were wrong; the 178/2048 byte count was right.
4. **"The drop table is 9/58 at `$13032` and Redux's row 2 is `22 00 18 21 0F 22 00 55 22 00`."**
   `$13032` is sixteen bytes before the first row. The real row 2 is
   `22 00 55 21 55 22 00 0F 00 22`. The *conclusion* — bombs at columns 1 and 6, not 1, 6 and 8 —
   survived; the bytes and the base did not.
5. **"`$066D` is dead on Redux; 24 reads can never be true."** `rupee.asm:97`, `:218`, `:244`, `:247`,
   `:255`. `$066D` is written, derived, and is what the shops compare against.
6. **"Every new Redux RAM address sits in a hole."** 75 of the 91 addresses Redux mentions are not
   named in `ram.py`, and most of those "collisions" are legitimate reuse of stock addresses (APU
   music state at `$0602`–`$0619`, quest flags, the save-slot player names at `$0638`/`$0640`).
   The conclusion held for the three that are genuinely new, but only after cross-referencing the
   stock RAM map. *Grepping every `$xxxx` and diffing address sets is not a RAM audit* — it
   conflates "Redux mentions this" with "Redux claims this", it conflates "not in `ram.py`" with
   "free in the game", and on the raw spellings it returns a confident zero (§RAM).
7. **"0 of 48 entrance spots come from square `$0C`."** Axis order. It is all 48.
8. **"One flipped byte at `$19D0F` gives 49/98 and 11,240 wrong cells."** 49/98 is right; **11,240 is
   not reproducible.** On stock, `$19D0F ^ $80` gives 11,188 and the eight masks on that one byte span
   3,668 to 11,616. 49/98 with 11,188 and exit 0 is the measurement.
9. **"`$0720` is a RAM address with six call sites in `youtube/beats.py`."** It is `1280x720`, the
   video resolution, in five files under `youtube/`. Scanning for three hex digits finds pixels.

## Dead code, and two findings that were already on file

Most of the dead code here is **already recorded by the person who found it**, and the honest thing
is to cite rather than re-report:

- `owroute.py:26` `RAFT = 420` — never referenced by `neighbors()`. Already noted, in the code, at
  `route5.py:201`: *"no raft edge at all, RAFT=420 being defined in owroute.py and never used in
  neighbors() - can"*. And `ram.py:53` is a different thing entirely under the same name: `RAFT =
  0x660`, the inventory bit, which `pickups.py:39` *does* read. Two meanings, one identifier, one of
  them dead.
- `ram.py:73` `MAX_BOMBS = 0x67C` — unreferenced by production code (the four sites use the literal
  `0x67C`), but it is pinned as the highest address in `testing/test_ram_addresses.py:124`, so it is
  a constant the project intends to keep.
- `profile.py:84` `room_stride` — a `Geometry` field no module reads, and `romdata.py:33-37` inlines
  the stride five times (`0x80`, `0x100`, `0x180`, `0x200`, `0x280`). Also already known and pinned:
  `testing/test_geometry_fallback.py:550` asserts the unread set *is* `["room_stride"]` and `:558`
  asserts `romdata.py` still inlines `0x80`, with a comment explaining that the inlined literal is
  *why* the field went unread.

Genuinely unremarked:

- `owmap.py:125` binds all six results of `_tables()` into `a, b, c, d, e, f`; `:130` immediately
  overwrites `a` with the armos offset, and `c` is never read again in `info()`.

## The suite, and one thing that is drift

The tests grew from 3 files to **19 `testing/test_*.py` on disk, 17 of them tracked**, **1,206
assert statements**, all emulator-free. Run in order:

```
pass=18 fail=1
FAIL testing/test_runner_trim.py:295
  assert cad == list(range(41, N, 4)) == [41, 45, …, 197], cad
AssertionError: [200]
```

`testing/test_runner_trim.py` is **untracked and not mine** — it belongs to another session working
in this tree, and I left it alone. Its two untracked siblings (`test_runner_list_hash.py`) pass.

`python3 testing/make_doc.py --check` reports `compared 207 docs against a fresh render: 0 drifted`,
exit 0 — a **content comparison**, not an mtime fast path. `.githooks/pre-commit` runs exactly that
and is tracked; `core.hooksPath = .githooks` is set in this clone, and the hook's own comment block
says plainly that hooks are not tracked by git so a fresh clone has to run the install step and CI
is the only real enforcement. There is no `.github/workflows`.

**And that check is passing here for a reason that will not travel.** `testing/test_make_doc.md`
exists on disk, is untracked, and is the doc for `test_make_doc.py`, which *is* tracked. Proved on a
clean export of `HEAD` rather than asserted:

```
$ d=$(mktemp -d); git archive HEAD | tar -x -C $d; cd $d
$ python3 testing/make_doc.py --check
  MISSING  test_make_doc.md
compared 207 docs against a fresh render: 1 drifted        EXIT=1
```

So the pre-commit hook fails for anyone who clones this repository today, and passes in this working
tree only because of an uncommitted generated file. `git add testing/test_make_doc.md` is the whole
fix. This is the "regenerated but uncommitted" state that no drift check can see and that a clean
`--check` in your own tree will always report as fine.

Still no CI and no aggregate runner — 17 hand-typed commands, or 19 now. That is a real gap and it
is open, not closed.

## Working / not working / deliberately not done

| | |
|---|---|
| **working** | stock `owmap.check()` 98/98; Redux 53/98 with the 45 failing screens pinned by name; `owmap.py` fully cartridge-keyed; the ROM diff measured and reproducible; all 7 `GEOMETRY` offsets confirmed against upstream `%org`; `make_doc.py --check` green over 207 docs; 18 of 19 test files green |
| **not working** | `owmap.check()` is not a gate (prints, exits 0, shows 20 of 45); `owroute._kb()` and `owroute.free()` unkeyed; `entrance_spots` loses 28 of 48 spots on Redux; 52/128 layout descriptors have no semantics layer; `drops.py` row 2's bomb columns are stock's; `0x72CA` is still read outside `Geometry`; 2 untracked test files, one of them failing |
| **deliberately not done** | no Redux walk yet, so `knowledge/rooms_redux.json` does not exist and 98/98 on Redux is not the goal; no attempt to fix the 45 failing screens — the decoder is right and the oracle is stale; no `GEOMETRY` row for Redux added yet (it changes no bytes); `testing/patch_rom_ips.py` / `ips_decode.py` left alone — wrong tools for this hack, but now well tested; `SKILL.md` files not touched |

One defect in this project's own tooling, worth keeping because it is *already* found and still not
fixed: `testing/ips_decode.py:9` documents the IPS truncate field as sitting **before** `EOF`. The
format puts it **after**. The code is right; the docstring is wrong, and a patch authored to the
documented layout is silently misparsed end to end — exit 0, `base md5 … UNCHANGED`, a right-sized
ROM, and a spurious `b'F'` written at `$00080`. `testing/test_ips_patch.py` already caught this:
its own docstring lists *"10. the truncate field, after EOF"* at `:20` and then says at `:55` that
the format **"disagrees with `ips_decode.py`'s OWN docstring, which puts the truncate field in the
wrong place"**, with four cases (`10d`, `10e`, `11`, `20`) pinned around it. The test is right, the
docstring is still wrong, and nobody has edited the docstring.

## What the next attempt needs

1. **`git add testing/test_make_doc.md`.** One line. Until it is committed the tracked pre-commit
   hook fails on a fresh clone and `--check` in this tree means nothing.
2. **Fix the two `owroute.py` caches** with `@_profile.keyed_cache`, and stamp `knowledge/tiles.json`
   with a cartridge. Do this before any other Redux work: until it is done, a process holding both
   cartridges is silently wrong.
3. **Make `owmap.check()` a gate**: print `profile.describe()` (it does not today) and exit non-zero
   on failure **for stock only**, leaving 53/98 as Redux's expected answer with
   `ZELDA_REQUIRE_REDUX=1` for a machine that has the cartridge.
4. **Add the Redux row to `GEOMETRY`.** A no-op on the decode; it flips `matched` and stops a
   misleading banner. Do it because the next thing after it is the semantics layer.
5. **Rewrite `entrance_spots` to key on the square code**, not on `0x24` under `0xF3`, and read the
   tiles through `owmap._square_tiles()`. This is the only finding here that is total rather than
   partial, and the fix is smaller than the diagnosis.
6. **Move `overworld.py:489` into `Geometry`** and add `"0x72CA"` to the literal tuple at
   `testing/test_profile.py:257-258`, which is the guard that would catch its return.
7. **Re-measure the lattice on Redux with one walk** and settle `overworld.py:462`, `:831`,
   `head.py:126` and `owroute.py:29` together — three sites, one fact.
8. **Decide the rupee encoding before walking anywhere that farms rupees.** `$066D` is derived on
   Redux; `$067A`/`$067B` are the authoritative pair above 99. One walk that crosses 100 settles it.
9. **Then, and only then, walk Redux's overworld** to write `knowledge/rooms_redux.json`, and re-run
   `check()`. Whatever number comes out is the new baseline; do not chase 98.
10. **Delete the dead code** in §Dead code. Five minutes, and `owroute.RAFT` in particular is a name
    that means two things.
11. **Write an aggregate test runner** and put the 19 files behind it. 17 hand-typed commands is why
    `test_runner_trim.py` can sit here failing and be discovered by a loop instead of by a person.

**The rule left behind.** *When a decoder disagrees with a recorded expectation, find out which of
them is describing the thing you are about to work on before you change either.* Forty-five of
ninety-eight screens were wrong because the knowledge base was recorded off a different overworld,
and every hour spent "fixing" the decoder would have made the harness confidently wrong. Measure
the disagreement, split it by cause, and let the split decide the milestone.
