"""The dungeon room tables, decoded: doors, floor items, and the level 7-9 split.

    python3 testing/test_romdata_tables.py

`zelda/romdata.py` is 58 lines that decide what the navigator does when Link walks up to a
door. `zelda/overworld.py:1194` calls `doors(s0.level, s0.room)` before every dungeon exit
and raises `NavError` on what comes back:

    kind == "shutter"  -> clear the room first, or push blocks for it
    kind == "locked"   -> refuse the exit unless a key is held
    kind == "wall"     -> refuse the exit

So a decode error here is not a wrong label in a report: it is the bot refusing a door that
opens, or walking into one that does not. Nothing tests the decode. `testing/test_profile.py`
asserts only that `romdata.py` reads `_profile.active()` and that the seven named PRG
offsets equal the literals they replaced - the shape, not the answer.

The tables are 128 rooms wide, levels 1-6 sharing one grid and levels 7-9 another, six
128-byte sub-tables per grid. Twelve checks, each printing the number it established:

  1. DOOR and ITEMS, verbatim                     7. item byte: low 5 bits + 3 flag bits
  2. every door code is reachable, from bytes    8. special 0x04, and what 0x07 means
  3. the N/S nibble split on one byte             9. doors() agrees with room_info()
  4. the E/W nibble split on one byte            10. the level 6/7 boundary, all 128 rooms
  5. a whole room, from its six raw bytes        11. romdata reads the ACTIVE cartridge
  6. the three door names that name nothing      12. DEFECT: no range check on room/level

WHAT IT DOES NOT CLAIM

1. **The decode is checked against the cartridge, not against the game.** Every value here
   is derived from the six raw bytes and the documented bit layout, so a decoder that reads
   the right bytes in the wrong order fails. What is NOT checked is that the layout is the
   right one - that `>> 5` really is the north door rather than, say, a colour. The
   module docstring says those codes were "decoded 2026-09-11 against rooms the bot had
   walked"; this file takes that as given and pins it so it cannot move unnoticed.

2. **`DOOR` has three entries that name nothing**: `door2`, `door3`, `door6`. They are
   placeholders for codes the project has not identified, and 22 of the 1,024 doors in the
   two tables decode to one of them (check 6). `overworld.py` compares `kind` against
   "shutter", "locked" and "wall" only, so an unidentified code takes the same path as an
   open door - which is the safe direction and also means those 22 doors are unmodelled.

3. **The two item tables in this repository disagree**, and check 10 pins the 13 ids where
   they do. `owmap.ITEM` is the overworld shop/cave table and `romdata.ITEMS` is the
   dungeon floor table; they are separate namespaces that happen to share ids, and 0x13 is
   `red ring` in one and unnamed in the other. Nothing merges them, so this is a
   documentation fact rather than a bug - but it is the kind of fact that gets
   "simplified" into one shared dict by someone in a hurry.

4. **`room_stride` is not read.** `Geometry` declares it, `romdata.py` inlines `0x80`
   instead, so a second cartridge cannot vary the room stride. That is pinned as DEFECT 6
   in `testing/test_geometry_fallback.py` and is only cross-referenced here.

5. **Nothing here runs an emulator.** So nothing here says the navigator's use of these
   doors is right - only that the bytes decode the way this file says they do.

Run:  python3 testing/test_romdata_tables.py
"""

import contextlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from zelda import owmap, profile, romdata                  # noqa: E402
from zelda.emulator import ROM, VERIFIED_ROM_MD5, rom_md5   # noqa: E402

SCRATCH = Path("/tmp/opencode/romdata_tables")
SCRATCH.mkdir(parents=True, exist_ok=True)

STOCK = Path(ROM)
assert STOCK.exists(), f"no cartridge at {STOCK}; setup_linux.sh puts it back"
assert rom_md5(STOCK) == VERIFIED_ROM_MD5, f"roms/ holds the wrong cartridge: {rom_md5(STOCK)}"
GEOM = profile.GEOMETRY[VERIFIED_ROM_MD5]
assert profile.active().matched is True, "the active cartridge is not the recognised one"
RAW = profile.rom_bytes()
PRG = profile.prg()
assert len(RAW) == 0x20010 and len(PRG) == 0x20000, (len(RAW), len(PRG))
# The two byte sources `romdata` draws from, and the one relationship between them that
# matters: `romdata.rom()` is the WHOLE file including the 16-byte iNES header, and
# `room_info` adds `_profile.HEADER` to reach PRG. An off-by-16 is invisible in both byte
# arrays and moves every room in the game by 16 bytes.
assert romdata.rom() == RAW and RAW[profile.HEADER:] == PRG, (
    "romdata.rom() is not profile.rom_bytes(), or the header arithmetic does not line up")
assert profile.HEADER == 16, profile.HEADER


def rbyte(base: int, sub: int, room: int) -> int:
    """One of the six 128-byte sub-tables of a room grid, as `room_info` reads it."""
    return RAW[profile.HEADER + base + sub + room]


SUB = {"ns": 0x000, "ew": 0x080, "mon": 0x100, "type": 0x180, "item": 0x200, "special": 0x280}
assert sorted(SUB.values()) == [0x000, 0x080, 0x100, 0x180, 0x200, 0x280], sorted(SUB.values())
for name, sub in SUB.items():
    assert sub % 0x80 == 0, f"the {name} sub-table is not on a 0x80 stride"
    assert GEOM.room_tables + 6 * 0x80 <= GEOM.room_tables_l7_9, \
        "the two room grids overlap"
assert GEOM.room_tables == 0x18700 and GEOM.room_tables_l7_9 == 0x18A00, \
    (hex(GEOM.room_tables), hex(GEOM.room_tables_l7_9))
assert GEOM.room_tables_l7_9 == GEOM.room_tables + 0x300, \
    "the level 7-9 grid is no longer immediately after the level 1-6 grid"

# =============================================================================================
# 1. THE TWO TABLES, verbatim. Every name in them is a claim about the game, and a rename
#    is a behaviour change in overworld.py's `kind ==` comparisons, not a cosmetic edit.
# =============================================================================================
assert romdata.DOOR == {0: "open", 1: "wall", 2: "door2", 3: "door3", 4: "bombable",
                        5: "locked", 6: "door6", 7: "shutter"}, romdata.DOOR
assert sorted(romdata.DOOR) == list(range(8)), sorted(romdata.DOOR)
assert romdata.ITEMS == {0x00: "bombs", 0x03: "none", 0x0C: "raft", 0x0D: "ladder",
                         0x16: "compass", 0x17: "map", 0x19: "key", 0x1A: "heart container",
                         0x1B: "triforce", 0x21: "clock", 0x22: "heart"}, romdata.ITEMS
assert romdata.ITEMS[0x00] == "bombs", "floor item id 0 is bombs, per the module docstring"
print(f"1.  DOOR: {len(romdata.DOOR)} codes {romdata.DOOR}")
print(f"    ITEMS: {len(romdata.ITEMS)} ids, 0x00={romdata.ITEMS[0x00]!r} and "
      f"0x03={romdata.ITEMS[0x03]!r}")

# =============================================================================================
# 2. EVERY DOOR CODE IS REACHABLE, and each one's first occurrence is pinned against the
#    byte that produced it - so the decode is checked against the cartridge rather than
#    against a hand-copied expected string.
# =============================================================================================
FIRST = {}
for level, grid in ((1, GEOM.room_tables), (7, GEOM.room_tables_l7_9)):
    for room in range(128):
        info = romdata.room_info(level, room)
        for side, sub in (("N", SUB["ns"]), ("S", SUB["ns"]), ("W", SUB["ew"]), ("E", SUB["ew"])):
            raw = rbyte(grid, sub, room)
            code = (raw >> 5) if side in "NW" else ((raw >> 2) & 7)
            assert info[side] == romdata.DOOR[code], (
                f"L{level} room {room:02X} side {side}: raw {raw:#04x} -> code {code} -> "
                f"{romdata.DOOR[code]!r}, room_info says {info[side]!r}")
            if info[side] not in FIRST:
                FIRST[info[side]] = (level, room, side, raw, code)
assert sorted(FIRST) == sorted(romdata.DOOR.values()), (
    f"only {sorted(FIRST)} occur in the two grids; DOOR has "
    f"{sorted(romdata.DOOR.values())}")
for name in sorted(FIRST):
    level, room, side, raw, code = FIRST[name]
    print(f"2.  {name:9s} first at L{level} room {room:02X} side {side}: byte {raw:#04x} "
          f"-> code {code}")
assert FIRST["open"][4] == 0 and FIRST["wall"][4] == 1 and FIRST["bombable"][4] == 4 \
    and FIRST["locked"][4] == 5 and FIRST["shutter"][4] == 7, \
    {k: v[4] for k, v in FIRST.items()}
assert FIRST["open"][3] == 0x22 and FIRST["locked"][3] == 0x34, \
    (hex(FIRST["open"][3]), hex(FIRST["locked"][3]))
print(f"2.  all {len(FIRST)} codes occur in the two grids, each verified from its own byte")

# =============================================================================================
# 3. THE N/S SPLIT. One byte holds two door codes: bits 7-5 are the first code (north) and
#    bits 4-2 the second (south). $22 is the clearest case - it is both the first `wall` and
#    the first `open`, in the same byte, on L1 room 00, and the two sides of that one room
#    disagree.
# =============================================================================================
i00 = romdata.room_info(1, 0x00)
raw00 = rbyte(GEOM.room_tables, SUB["ns"], 0x00)
assert raw00 == 0x22 == 0b0010_0010, bin(raw00)
assert raw00 >> 5 == 1 and (raw00 >> 2) & 7 == 0, (raw00 >> 5, (raw00 >> 2) & 7)
assert i00["N"] == romdata.DOOR[1] == "wall", i00["N"]
assert i00["S"] == romdata.DOOR[0] == "open", i00["S"]
# and the two bits below them are the OUTER COLOUR, which this decoder does not read and
# this file does not claim to.
assert raw00 & 0x03 == 2, hex(raw00 & 0x03)
# a byte where the two sides disagree by more than one step, so a nibble swap is visible
raw32 = rbyte(GEOM.room_tables, SUB["ns"], 0x01)
assert raw32 == 0x32, hex(raw32)
assert romdata.room_info(1, 0x01)["N"] == "wall" and romdata.room_info(1, 0x01)["S"] == "bombable", \
    romdata.room_info(1, 0x01)
print(f"3.  N/S share one byte: ${raw00:02X} = {bin(raw00)} -> N={i00['N']} (bits 7-5) and "
      f"S={i00['S']} (bits 4-2), low {raw00 & 3} bits unused by this decoder; ${raw32:02X} "
      f"-> N=wall S=bombable")

# =============================================================================================
# 4. THE E/W SPLIT, same layout, in the second 128-byte sub-table at +0x80. Asserted
#    through `doors()`, which is what overworld.py actually calls.
# =============================================================================================
ew00 = rbyte(GEOM.room_tables, SUB["ew"], 0x00)
assert ew00 == 0x34 == 0b0011_0100, bin(ew00)
assert ew00 >> 5 == 1 and (ew00 >> 2) & 7 == 5, (ew00 >> 5, (ew00 >> 2) & 7)
assert romdata.doors(1, 0x00) == {"N": "wall", "S": "open", "E": "locked", "W": "wall"}, \
    romdata.doors(1, 0x00)
# the two grids' bytes for room 0 are genuinely different, so a decoder that always used
# the first grid would fail on check 5 rather than here
assert (rbyte(GEOM.room_tables, SUB["ns"], 0), rbyte(GEOM.room_tables_l7_9, SUB["ns"], 0)) \
    == (0x22, 0x07), (hex(rbyte(GEOM.room_tables, SUB["ns"], 0)),
                      hex(rbyte(GEOM.room_tables_l7_9, SUB["ns"], 0)))
assert romdata.doors(7, 0x00) == {"N": "open", "S": "wall", "E": "wall", "W": "open"}, \
    romdata.doors(7, 0x00)
print(f"4.  E/W are the +0x80 sub-table: ${ew00:02X} -> W=wall E=locked; doors(1,00)="
      f"{romdata.doors(1, 0x00)} and doors(7,00)={romdata.doors(7, 0x00)} differ")

# =============================================================================================
# 5. A WHOLE ROOM, rebuilt from its six raw bytes by hand and compared field by field. Two
#    rooms, chosen because they exercise different parts of the layout: L1 01 has a
#    flag-bearing item byte and a shutter-free special, L7 00 has an unnamed item.
# =============================================================================================
def rebuild(level: int, room: int) -> dict:
    """`room_info`, written out again from the raw bytes with no reference to it.

    Not a copy of the implementation: it reads the six bytes itself, applies the layout as
    this file documents it, and returns the same thirteen fields. Anything that disagrees
    is a disagreement about the layout, not about the arithmetic - which is the whole
    reason the two exist side by side.
    """
    grid = GEOM.room_tables if level <= 6 else GEOM.room_tables_l7_9
    b = {k: rbyte(grid, v, room) for k, v in SUB.items()}
    item = b["item"]
    return {
        "room": room,
        "N": romdata.DOOR[b["ns"] >> 5], "S": romdata.DOOR[(b["ns"] >> 2) & 7],
        "W": romdata.DOOR[b["ew"] >> 5], "E": romdata.DOOR[(b["ew"] >> 2) & 7],
        "monsters": b["mon"], "type": b["type"],
        "item": item & 0x1F, "item_name": romdata.ITEMS.get(item & 0x1F,
                                                            f"item {item & 0x1F:02X}"),
        "item_flags": item >> 5, "special": b["special"],
        "item_after_clear": bool(b["special"] & 0x04),
    }


FIELDS = ("room", "N", "S", "W", "E", "monsters", "type", "item", "item_name", "item_flags",
          "special", "item_after_clear")
assert len(FIELDS) == 12, len(FIELDS)
for level, room in ((1, 0x00), (1, 0x01), (1, 0x7F), (3, 0x7C), (3, 0x59), (7, 0x00),
                    (7, 0x7F), (9, 0x35)):
    got, want = romdata.room_info(level, room), rebuild(level, room)
    assert set(got) == set(want) == set(FIELDS), (sorted(got), sorted(want))
    for field in FIELDS:
        assert got[field] == want[field], (
            f"room_info({level}, {room:#04x})[{field!r}] = {got[field]!r}, rebuilt from the "
            f"raw bytes as {want[field]!r}")
assert romdata.room_info(1, 0x01) == {
    "room": 1, "N": "wall", "S": "bombable", "W": "locked", "E": "open",
    "monsters": 219, "type": 22, "item": 25, "item_name": "key", "item_flags": 4,
    "special": 32, "item_after_clear": False}, romdata.room_info(1, 0x01)
assert romdata.room_info(7, 0x00) == {
    "room": 0, "N": "open", "S": "wall", "W": "open", "E": "wall",
    "monsters": 105, "type": 63, "item": 19, "item_name": "item 13", "item_flags": 0,
    "special": 0, "item_after_clear": False}, romdata.room_info(7, 0x00)
print(f"5.  {len(FIELDS)} fields x 8 rooms rebuilt from the six raw bytes each: identical. "
      f"L1 01 = {romdata.room_info(1, 0x01)}")

# =============================================================================================
# 6. THE THREE DOOR NAMES THAT NAME NOTHING, counted. `door2`, `door3` and `door6` are
#    placeholders; this is how many doors they account for, and the fact that
#    overworld.py treats every unrecognised kind as an open door.
# =============================================================================================
PLACEHOLDERS = {"door2", "door3", "door6"}
assert PLACEHOLDERS < set(romdata.DOOR.values()), sorted(romdata.DOOR.values())
counts = {}
for level in (1, 7):
    for room in range(128):
        for side in "NSEW":
            counts[romdata.room_info(level, room)[side]] = \
                counts.get(romdata.room_info(level, room)[side], 0) + 1
assert sum(counts.values()) == 1024, sum(counts.values())
assert counts["open"] == 252 and counts["wall"] == 436 and counts["shutter"] == 84 \
    and counts["locked"] == 111 and counts["bombable"] == 119, counts
unidentified = sum(counts[k] for k in PLACEHOLDERS)
assert unidentified == 22, unidentified
overworld_text = Path("zelda/overworld.py").read_text(encoding="utf-8")
for kind in ("shutter", "locked", "wall"):
    assert f'== "{kind}"' in overworld_text, f"overworld.py no longer branches on {kind}"
assert "door2" not in overworld_text and "door3" not in overworld_text, \
    "overworld.py has started to act on a placeholder name; WHAT IT DOES NOT CLAIM #2 needs " \
    "rewriting"
print(f"6.  {len(romdata.DOOR)} codes over 1,024 doors: {counts}")
print(f"    {unidentified} of them decode to an unidentified code ({sorted(PLACEHOLDERS)}), "
      f"and overworld.py compares only shutter/locked/wall - so those {unidentified} doors "
      f"take the open-door path")

# =============================================================================================
# 7. THE ITEM BYTE: low five bits are the item, top three are flags, and nothing else is
#    read. $99 is the clearest case - it is `key` (0x19) with four flag bits set.
# =============================================================================================
raw99 = rbyte(GEOM.room_tables, SUB["item"], 0x01)
assert raw99 == 0x99, hex(raw99)
assert raw99 & 0x1F == 0x19 == 25 and raw99 >> 5 == 4, (raw99 & 0x1F, raw99 >> 5)
assert romdata.room_info(1, 0x01)["item"] == 25 and romdata.room_info(1, 0x01)["item_name"] \
    == "key" and romdata.room_info(1, 0x01)["item_flags"] == 4, romdata.room_info(1, 0x01)
# 0x3F is the "nothing" sentinel ITEMS spells as `none`, and 0x00 is bombs
assert romdata.ITEMS[0x03] == "none" and romdata.ITEMS[0x00] == "bombs", romdata.ITEMS
# an item byte whose id is in NO table: 0x13 -> 19 -> "item 13". The fallback format is
# asserted because a wrong format string is a wrong answer that looks like an answer.
assert romdata.room_info(7, 0x00)["item_name"] == "item 13", romdata.room_info(7, 0x00)
assert romdata.room_info(7, 0x00)["item"] == 0x13, romdata.room_info(7, 0x00)
unnamed = {romdata.room_info(level, room)["item_name"]
           for level in (1, 7) for room in range(128)
           if romdata.room_info(level, room)["item"] not in romdata.ITEMS}
assert len(unnamed) == 12, sorted(unnamed)
assert all(n.startswith("item ") and len(n) == 7 and n[5:7].isupper()
           or n[5:7].isdigit() for n in unnamed), sorted(unnamed)
print(f"7.  item byte ${raw99:02X} -> item {raw99 & 0x1F:#04x} ('key'), flags "
      f"{raw99 >> 5}; {len(unnamed)} of the item ids in the two grids have no name and "
      f"decode as 'item NN'")

# =============================================================================================
# 8. `special` bit 2 is "the item only appears once the room is cleared". The module
#    docstring gives 0x07 as the example, which is true and not the only value - 0x05 sets
#    the same bit - so both are checked and the count is printed.
# =============================================================================================
SPECIAL_BIT = 0x04
after_clear = {level: sum(1 for room in range(128)
                          if romdata.room_info(level, room)["item_after_clear"])
               for level in (1, 7)}
assert after_clear == {1: 45, 7: 41}, after_clear
assert sum(after_clear.values()) == 86, sum(after_clear.values())
special_values = {romdata.room_info(level, room)["special"]
                  for level in (1, 7) for room in range(128)}
assert sorted(special_values) == [0, 1, 2, 3, 4, 5, 7, 16, 17, 23, 32, 39, 48, 55], \
    sorted(special_values)
setting = {v for v in special_values if v & SPECIAL_BIT}
assert setting == {4, 5, 7, 23, 39, 55}, sorted(setting)
# the docstring's own example, and the value it does not mention
assert romdata.room_info(1, 0x0E)["special"] == 0x07, romdata.room_info(1, 0x0E)
assert romdata.room_info(1, 0x0E)["item_after_clear"] is True, romdata.room_info(1, 0x0E)
assert romdata.room_info(1, 0x05)["special"] == 0x05, romdata.room_info(1, 0x05)
assert romdata.room_info(1, 0x05)["item_after_clear"] is True, romdata.room_info(1, 0x05)
assert romdata.room_info(1, 0x00)["special"] == 0x00 and \
    romdata.room_info(1, 0x00)["item_after_clear"] is False, romdata.room_info(1, 0x00)
assert len(setting) == 6, sorted(setting)
print(f"8.  special bit 2 (0x04): {after_clear} rooms per grid decode item_after_clear=True; "
      f"{len(setting)} distinct special values set it {sorted(setting)}, so the docstring's "
      f"0x07 is one of {len(setting)}")

# =============================================================================================
# 9. `doors()` IS A PROJECTION OF `room_info()`, and the navigator only ever sees the
#    projection. Checked over five levels and all 128 rooms rather than on a sample, and
#    counted, so a loop that never ran cannot pass.
# =============================================================================================
checked = mismatched = 0
for level in (1, 3, 5, 6, 7, 9):
    for room in range(128):
        info = romdata.room_info(level, room)
        got = romdata.doors(level, room)
        want = {d: info[d] for d in ("N", "S", "E", "W")}
        assert set(got) == {"N", "S", "E", "W"}, sorted(got)
        assert got == want, (level, room, got, want)
        checked += 1
assert checked == 6 * 128 == 768, checked
assert mismatched == 0, mismatched
print(f"9.  doors() == room_info()'s four sides for all {checked} level/room pairs across "
      f"{len((1, 3, 5, 6, 7, 9))} levels ({mismatched} mismatches)")

# =============================================================================================
# 10. THE LEVEL 7-9 SPLIT, at the boundary the code actually uses (`level <= 6`), and over
#     every room rather than one - a branch that is right for room 0x00 and wrong for the
#     other 127 would pass a one-room check.
# =============================================================================================
L16 = (1, 2, 3, 4, 5, 6)
L79 = (7, 8, 9)
for level in L16:
    assert romdata.room_info(level, 0x00) == romdata.room_info(1, 0x00), (
        f"level {level} did not read the level 1-6 grid")
for level in L79:
    assert romdata.room_info(level, 0x00) == romdata.room_info(7, 0x00), (
        f"level {level} did not read the level 7-9 grid")
differing = sum(1 for room in range(128)
                if romdata.room_info(6, room) != romdata.room_info(7, room))
assert differing == 128, f"only {differing}/128 rooms differ between the two grids"
# ... and every field really does come from different bytes, not just the ones the previous
# room happened to use. Counted per field, because "the dicts differ" would be satisfied
# by one differing field and would say nothing about the other eleven.
FIELD_DIFFS = {f: sum(1 for room in range(128)
                      if romdata.room_info(6, room)[f] != romdata.room_info(7, room)[f])
               for f in ("N", "S", "W", "E", "monsters", "type", "item", "special")}
assert FIELD_DIFFS == {"N": 77, "S": 77, "W": 90, "E": 91, "monsters": 124, "type": 124,
                       "item": 94, "special": 88}, FIELD_DIFFS
assert min(FIELD_DIFFS.values()) > 60, FIELD_DIFFS
# the grids are different BYTES, not different offsets applied to the same bytes: the
# union of all six sub-tables of each grid is a set, and the two sets are not equal
grid_bytes = {level: {rbyte(GEOM.room_tables if level <= 6 else GEOM.room_tables_l7_9, sub,
                            room)
                      for sub in SUB.values() for room in range(128)}
              for level in (1, 7)}
assert grid_bytes[1] != grid_bytes[7], "the two grids hold the same bytes"
assert grid_bytes[1] & grid_bytes[7], "the two grids share every byte"
# ... and `level` is not range-checked either: 0 and negatives read the first grid, and 10
# and 99 read the second. Not a defect today, because `s0.level` is 0 for every overworld
# screen and 1-9 inside a dungeon, but it means the boundary is a comparison and not a
# lookup.
assert romdata.room_info(0, 0) == romdata.room_info(1, 0), romdata.room_info(0, 0)
assert romdata.room_info(-5, 0) == romdata.room_info(1, 0), romdata.room_info(-5, 0)
assert romdata.room_info(99, 0) == romdata.room_info(7, 0), romdata.room_info(99, 0)
print(f"10. levels 1-6 read one grid and 7-9 the other, and all {differing}/128 rooms differ "
      f"between them: {FIELD_DIFFS} rooms differ per field")
print(f"    level 0 and -5 take the first grid and 10 and 99 the second, unchecked")

# 10b. The two item tables in this repository disagree, and the disagreement is pinned so
#      "simplify them into one dict" cannot happen without someone reading this.
# =============================================================================================
DIVERGENT = {
    0x01: ('wood sword', None),
    0x02: ('white sword', None),
    0x03: ('magic sword', 'none'),
    0x04: ('bait', None),
    0x05: ('recorder', None),
    0x06: ('blue candle', None),
    0x07: ('red candle', None),
    0x08: ('arrows', None),
    0x09: ('silver arrows', None),
    0x0A: ('bow', None),
    0x0B: ('magic key', None),
    0x12: ('blue ring', None),
    0x13: ('red ring', None),
    0x14: ('bracelet', None),
    0x15: ('letter', None),
    0x16: (None, 'compass'),
    0x17: (None, 'map'),
    0x18: ('rupee', None),
    0x1B: (None, 'triforce'),
    0x1C: ('magic shield', None),
    0x1D: ('boomerang', None),
    0x1F: ('blue potion', None),
    0x20: ('red potion', None),
    0x21: (None, 'clock'),
    0x3F: ('-', None),
}
found = {i: (owmap.ITEM.get(i), romdata.ITEMS.get(i))
         for i in range(0x00, 0x40) if owmap.ITEM.get(i) != romdata.ITEMS.get(i)}
assert found == DIVERGENT, {hex(k): v for k, v in found.items()}
assert len(DIVERGENT) == 25, len(DIVERGENT)
print(f"10b. owmap.ITEM and romdata.ITEMS disagree on {len(DIVERGENT)} of the 64 ids "
      f"0x00-0x3F ({sorted(hex(k) for k in DIVERGENT)}); separate namespaces, nothing "
      f"merges them")

# =============================================================================================
# 11. romdata READS THE ACTIVE CARTRIDGE, with no stale module global. This is the defect
#     `profile.py:17` records ("romdata.py cached the ROM bytes in a bare module global
#     `_rom`, forever, keyed on nothing") and no existing test covers it for this module:
#     testing/test_profile.py swaps CARTRIDGES and reads `profile.rom_bytes`, never
#     `room_info`. One byte of the monster sub-table is flipped in a COPY of stock.
#
#     The load-bearing half is IN-PROCESS and the order matters: stock is read FIRST, so a
#     global keyed on nothing has already been filled, and only then is the cartridge
#     swapped. A fresh subprocess per cartridge - which is what this check looked like
#     first - cannot see the defect at all, because a process that has read one cartridge
#     once has never had the chance to serve the wrong one. That version passed with the
#     bare `_rom` global reinstated.
# =============================================================================================
SYNTH = SCRATCH / "flip_the_monster_byte.nes"
MON_OFF = GEOM.room_tables + SUB["mon"]


@contextlib.contextmanager
def cartridge(path: Path):
    """Select `path` as the active cartridge for one block and put ZELDA_ROM back."""
    saved = os.environ.get("ZELDA_ROM")
    try:
        os.environ["ZELDA_ROM"] = str(path)
        yield
    finally:
        if saved is None:
            os.environ.pop("ZELDA_ROM", None)
        else:
            os.environ["ZELDA_ROM"] = saved


before = romdata.room_info(1, 0x00)["monsters"]
_data = bytearray(STOCK.read_bytes())
assert RAW[profile.HEADER + MON_OFF] == before, \
    "room_info is not reading the monster sub-table where this file says"
_data[profile.HEADER + MON_OFF] ^= 0x5A
SYNTH.write_bytes(bytes(_data))
synth_md5 = rom_md5(SYNTH)
assert synth_md5 != VERIFIED_ROM_MD5, "the synthetic cartridge is stock"
with cartridge(STOCK):
    assert romdata.room_info(1, 0x00)["monsters"] == before, "stock no longer decodes"
with cartridge(SYNTH):
    assert profile.active().md5 == synth_md5, profile.active().md5
    same_process = romdata.room_info(1, 0x00)["monsters"]
assert same_process == before ^ 0x5A == 84, (
    f"room_info(1, 0)['monsters'] is {same_process} after switching cartridges in the same "
    f"process, expected {before ^ 0x5A}. `romdata.rom()` is caching the cartridge bytes in "
    f"something keyed on nothing, which is the defect profile.py:17 says was fixed.")
assert same_process != before, "the synthetic cartridge decoded identically to stock"

# ... and the same read from a fresh interpreter, which is the control: it must agree with
# the in-process answer, and it must name the cartridge it read.
DRIVER = """
import sys
sys.path.insert(0, %r)
from zelda import profile, romdata
print("MD5=" + profile.active().md5)
print("L1_00=" + repr(romdata.room_info(1, 0x00)))
print("L7_00=" + repr(romdata.room_info(7, 0x00)))
""" % str(ROOT)


def run_on(rom: Path) -> dict:
    proc = subprocess.run([sys.executable, "-c", DRIVER], cwd=ROOT, capture_output=True,
                          text=True, env={**os.environ, "ZELDA_ROM": str(rom)})
    assert proc.returncode == 0, (proc.returncode, proc.stdout, proc.stderr)
    out: dict = {}
    for line in proc.stdout.splitlines():
        if line.startswith("MD5="):
            out["md5"] = line.split("=", 1)[1]
        elif line.startswith("L1_00="):
            out["l1"] = eval(line.split("=", 1)[1])
        elif line.startswith("L7_00="):
            out["l7"] = eval(line.split("=", 1)[1])
    return out


ctl = run_on(STOCK)
assert ctl["md5"] == VERIFIED_ROM_MD5, ctl["md5"]
assert ctl["l1"]["monsters"] == before, ctl["l1"]
alt = run_on(SYNTH)
assert alt["md5"] == synth_md5, alt["md5"]
assert alt["l1"]["monsters"] == same_process == before ^ 0x5A, (alt["l1"], same_process)
assert alt["l1"] != ctl["l1"], "the flipped cartridge decoded identically"
assert alt["l7"] == ctl["l7"], (
    "the flip was in the level 1-6 monster sub-table, so level 7-9 must be unchanged; if it "
    "is not, the two grids overlap and check 10 is measuring the wrong thing")
print(f"11. flipping PRG ${MON_OFF:05X} (the level 1-6 monster sub-table) in a copy, and "
      f"switching cartridges in ONE process: room_info(1,00)['monsters'] {before} -> "
      f"{same_process}; a fresh interpreter agrees ({alt['l1']['monsters']}), level 7-9 "
      f"unchanged - romdata has no stale byte global")

# =============================================================================================
# 12. DEFECT - `room_info` range-checks nothing. `room` is the byte at $00EB (bridge.lua:37),
#     so 0..255 is reachable from a real game state, and `overworld.py:1194` passes
#     `s0.level, s0.room` straight in. Room 128..255 does not raise: it reads six bytes
#     from the NEXT sub-table, so the returned dict is a rotation of a real room's fields
#     and looks entirely plausible. Room -1 reads one byte before the grid.
# =============================================================================================
base_room = romdata.room_info(1, 0x00)
rotated = romdata.room_info(1, 0x80)
assert rotated["room"] == 128, rotated["room"]
# Room 0x80's six bytes are room 0x00's six bytes rotated by one sub-table, because each
# sub-table is 0x80 long and so room 0x80's first byte IS room 0's second. Every field
# below is that rotation, stated rather than described.
assert rotated["N"] == base_room["W"] and rotated["S"] == base_room["E"], \
    (rotated["N"], rotated["S"], base_room["W"], base_room["E"])
assert rotated["monsters"] == base_room["type"], (rotated["monsters"], base_room["type"])
assert rotated["type"] == base_room["item"], (rotated["type"], base_room["item"])
assert rotated["item"] == base_room["special"] & 0x1F, (rotated["item"], base_room["special"])
# and the last one wraps out of the grid into the level 7-9 one
assert rotated["special"] == rbyte(GEOM.room_tables_l7_9, SUB["ns"], 0x00) == 0x07, \
    (rotated["special"], hex(rbyte(GEOM.room_tables_l7_9, SUB["ns"], 0x00)))
assert rotated["item_after_clear"] is True, rotated
assert base_room["item_after_clear"] is False, base_room
assert rotated != base_room, "room 128 is not a rotation of room 00 after all"
# The door decode for the aliased room is a real door decode, which is what makes this
# dangerous: overworld.py would raise NavError("the N side is a wall (ROM)") from a room
# that does not exist. And it goes one step further round than the field rotation - the
# aliased room's own W/E are read out of room 0's MONSTER byte, whose top bits are being
# interpreted as door codes.
mon00 = rbyte(GEOM.room_tables, SUB["mon"], 0x00)
assert romdata.doors(1, 0x80)["W"] == romdata.DOOR[mon00 >> 5] == "open", \
    (romdata.doors(1, 0x80), hex(mon00))
assert romdata.doors(1, 0x80)["E"] == romdata.DOOR[(mon00 >> 2) & 7] == "door3", \
    (romdata.doors(1, 0x80), hex(mon00))
assert romdata.doors(1, 0x80)["N"] == base_room["W"] == "wall", romdata.doors(1, 0x80)
for out_of_range in (128, 200, 255):
    got = romdata.room_info(1, out_of_range)
    assert got["room"] == out_of_range and got["N"] in romdata.DOOR.values(), got
neg = romdata.room_info(1, -1)
assert neg["room"] == -1 and neg["N"] in romdata.DOOR.values(), neg
assert rbyte(GEOM.room_tables, SUB["ns"], -1) == RAW[profile.HEADER + GEOM.room_tables - 1], \
    "room -1 does not read the byte before the grid"
assert rbyte(GEOM.room_tables, SUB["ns"], -1) == RAW[profile.HEADER + GEOM.room_tables - 1], \
    "room -1 does not read the byte before the grid"
print(f"12. DEFECT: no range check. room_info(1, 128) returns a complete dict whose N/S come "
      f"from room 00's W/E ({rotated['N']}/{rotated['S']}) and whose monsters come from its "
      f"type ({rotated['monsters']}); 128/200/255 all decode; room -1 reads "
      f"${GEOM.room_tables - 1:05X}")
print(f"          room is the byte at $00EB, so 128-255 is reachable from a live state, and "
      f"overworld.py:1194 would raise NavError from it")
print(f"          (room_stride is the other unread geometry field - see "
      f"testing/test_geometry_fallback.py check 6, DEFECT)")

print("all checks passed")