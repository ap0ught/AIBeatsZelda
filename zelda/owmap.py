"""The whole overworld, decoded from the cartridge: every screen as the same 22 x 32 grid of 8 px tile ids that
read_cells() returns from RAM, plus what each screen hides (cave type, shop wares, secrets, Armos items).

This is reading the ROM file on disk, not the running game: planning knowledge, like a map on the table. The
decoder was worked out against the disassembly (RoomLayoutsOW at PRG $15418, the column directory at $19D0F,
primary/secondary square tables at $1697C) and is validated against every screen the bot has actually walked
(knowledge/rooms.json) by check()."""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import profile as _profile

HARNESS = Path(__file__).resolve().parent.parent


def ROM_PATH() -> Path:
    """Which cartridge, resolved per call.

    This used to be a module-level `ROM_PATH = ROM`, captured at import time, which meant a
    `ZELDA_ROM` set after `import zelda.owmap` was silently ignored - the module had
    already read the environment and stored the answer. It is a function now so that a
    two-cartridge workflow in one process cannot serve the wrong geometry; see
    zelda/profile.py and issue #9.
    """
    return _profile.selected_path()

ITEM = {0: 'bombs', 1: 'wood sword', 2: 'white sword', 3: 'magic sword', 4: 'bait', 5: 'recorder', 6: 'blue candle',
        7: 'red candle', 8: 'arrows', 9: 'silver arrows', 0xA: 'bow', 0xB: 'magic key', 0xC: 'raft', 0xD: 'ladder',
        0x12: 'blue ring', 0x13: 'red ring', 0x14: 'bracelet', 0x15: 'letter', 0x18: 'rupee', 0x19: 'key',
        0x1A: 'heart container', 0x1C: 'magic shield', 0x1D: 'boomerang', 0x1F: 'blue potion', 0x20: 'red potion',
        0x22: 'heart', 0x3F: '-'}
CAVE = {0x10: 'wood sword', 0x11: 'heart container', 0x12: 'white sword', 0x13: 'magic sword', 0x14: 'warp',
        0x15: 'hint', 0x16: 'gamble', 0x17: 'door repair', 0x18: 'letter', 0x19: 'hint', 0x1A: 'potion shop',
        0x1B: 'pay hint', 0x1C: 'pay hint', 0x1D: 'shop', 0x1E: 'shop', 0x1F: 'shop', 0x20: 'shop',
        0x21: 'secret 30', 0x22: 'secret 100', 0x23: 'secret 10'}
SPECIAL = {0x26: 'push rock', 0x27: 'bomb wall', 0x28: 'burn tree', 0x29: 'push grave'}
# how a shut secret is drawn (TL, BL, TR, BR): boulder, rock face, tree; measured against walked screens
CLOSED = {0x26: (0xC8, 0xC9, 0xCA, 0xCB), 0x27: (0xD8, 0xD9, 0xDA, 0xDB), 0x28: (0xC4, 0xC5, 0xC6, 0xC7),
          0x29: (0xBC, 0xBD, 0xBE, 0xBF)}


def _prg() -> bytes:
    """PRG bytes for the currently selected cartridge.

    This was `@lru_cache(maxsize=1)`, and `maxsize=1` is a cache *size*, not a cache key:
    it cannot express "a different cartridge", so swapping the ROM left the first
    cartridge's bytes in place and a second cartridge in the same process decoded against
    the first one's geometry. The profile keys the bytes on md5 instead, which is the
    property that was actually being relied on.
    """
    return _profile.prg()


def _tables():
    prg = _prg()
    lb = _profile.active().geometry.ow_effects
    return [prg[lb + k * 0x80: lb + (k + 1) * 0x80] for k in range(6)]


def _column(desc: int) -> list[int]:
    prg = _prg()
    cd = _profile.active().geometry.ow_col_dir
    col_dir = [0x14000 + ((prg[cd + 2 * k] | prg[cd + 1 + 2 * k] << 8) - 0x8000) for k in range(16)]
    base, idx = col_dir[desc >> 4], desc & 0x0F
    p = base - 1
    while True:
        p += 1
        if prg[p] & 0x80:
            idx -= 1
            if idx < 0:
                break
    sq, rep = [], 0
    while len(sq) < 11:
        b = prg[p]
        sq.append(b & 0x3F)
        if b & 0x40:
            rep ^= 1
            if rep:
                continue
        p += 1
    return sq


@_profile.keyed_cache
def squares(room: int) -> tuple:
    """16 columns x 11 square codes (16 px squares) for an overworld screen."""
    prg = _prg()
    uid = _tables()[3][room] & 0x7F
    base = _profile.active().geometry.ow_layouts
    cols = prg[base + uid * 16: base + uid * 16 + 16]
    return tuple(tuple(_column(c)) for c in cols)


def _square_tiles(s: int) -> list[int]:
    prg = _prg()
    g = _profile.active().geometry
    at = g.ow_squares + g.ow_squares_skip
    prim = prg[at: at + 0x38]
    sec = prg[at + 0x38: at + 0x38 + 64]
    if s >= 0x10:
        p = prim[s]
        return [p, p + 1, p + 2, p + 3]          # TL, BL, TR, BR
    return list(sec[s * 4: s * 4 + 4])


@_profile.keyed_cache
def cells(room: int) -> tuple:
    """cells[row][col] of 8 px tile ids, as read_cells() would return on that screen (secrets still closed)."""
    g = [[0] * 32 for _ in range(22)]
    for sx, col in enumerate(squares(room)):
        for sy, s in enumerate(col):
            if s in CLOSED:                       # a secret still shut looks like the scenery around it
                tl, bl, tr, br = CLOSED[s]
            else:
                tl, bl, tr, br = _square_tiles(s)
            g[2 * sy][2 * sx], g[2 * sy + 1][2 * sx] = tl, bl
            g[2 * sy][2 * sx + 1], g[2 * sy + 1][2 * sx + 1] = tr, br
    return tuple(tuple(r) for r in g)


def info(room: int, quest: int = 1) -> dict:
    """What the screen hides in the given quest: cave kind, wares, the secret that opens it and where."""
    a, b, c, d, e, f = _tables()
    prg = _prg()
    q = f[room] >> 6                                  # 0 both quests, 1 first only, 2 second only
    cave = b[room] >> 2
    out = {"room": room, "cave": None, "kind": None, "wares": [], "secret": None, "armos_item_x": None}
    a = _profile.active().geometry.armos
    armos = dict(zip(prg[a:a + 7], prg[a + 7:a + 14]))
    if room in armos:
        out["armos_item_x"] = armos[room]
    if q not in (0, quest):
        return out
    out["cave"] = cave
    out["kind"] = CAVE.get(cave, f"level {cave}" if 0 < cave < 10 else None)
    if 0x1A <= cave <= 0x20:
        i = cave - 0x10
        items, prices = e[i * 3: i * 3 + 3], e[60 + i * 3: 60 + i * 3 + 3]
        out["wares"] = [(ITEM.get(x & 0x3F, hex(x & 0x3F)), p) for x, p in zip(items, prices) if x & 0x3F != 0x3F]
    for cx, col in enumerate(squares(room)):
        for ry, s in enumerate(col):
            if s in SPECIAL:
                out["secret"] = (SPECIAL[s], cx * 16, ry * 16 + 64)
    return out


ROOMS_PATH = HARNESS / "knowledge" / "rooms.json"


def rooms_kb_md5() -> str | None:
    """The md5 of the cartridge `knowledge/rooms.json` was recorded by walking, or None.

    This file is a RECORD OF A WALK, so which cartridge was walked is a fact about it rather than
    about the code reading it - and the gate needs to know, because "45 screens do not decode" means
    a regression on the recorded cartridge and a correct answer on any other one. Stamped 2026-10-05
    with the same device `knowledge/tiles.json` carries; see `testing/test_owmap_gate.py`.

    None means "unstamped", which is the state of every knowledge file written before the stamps
    existed. The gate treats it as untrustworthy rather than assuming stock: an unstamped oracle
    cannot vouch for any cartridge.
    """
    v = json.loads(ROOMS_PATH.read_text(encoding="utf-8")).get("md5")
    return v if isinstance(v, str) else None


def check() -> tuple[int, int, list]:
    """Compare the decoded screens with every overworld screen the bot has walked. Returns (screens, exact, diffs)."""
    rooms = json.loads(ROOMS_PATH.read_text(encoding="utf-8"))
    n = exact = 0
    diffs = []
    for key, v in rooms.items():
        if not isinstance(v, dict):
            continue                         # the cartridge stamp, not a screen
        if key.startswith("L") or len(v.get("cells", "")) != 1408:
            continue
        room = int(key, 16)
        raw = bytes.fromhex(v["cells"])
        seen = [[raw[r * 32 + c] for c in range(32)] for r in range(22)]
        mine = cells(room)
        bad = [(r, c, seen[r][c], mine[r][c]) for r in range(22) for c in range(32) if seen[r][c] != mine[r][c]]
        n += 1
        if not bad:
            exact += 1
        else:
            diffs.append((key, len(bad), bad[:4]))
    return n, exact, diffs


def _gate() -> int:
    """`python3 -m zelda.owmap` as a gate, and what it is allowed to gate on.

    `check()` used to be followed by a print and nothing else: `owmap.py` had no `sys.exit` in
    `__main__`, so one flipped byte at `ow_col_dir` gave 49 of 98 and 11,188 wrong cells and
    **exit 0**. The output also named neither the cartridge nor whether it was recognised, and
    `diffs[:20]` printed 20 of the 49 failing screens - so two thirds of the damage was not even on
    the screen, and "49 of 98" could have been a bad decode or a bad knowledge base with nothing on
    the terminal to tell the two apart. That ambiguity is what `journal/47` cost a day over.

    So this prints `profile.describe()` first, prints **every** failing screen, and returns an exit
    code. The exit code is the delicate part.

    So the rule is not "stock or not" - it is **"is leniency earned?"**, and there are three cases,
    distinguished rather than lumped:

    | the selected cartridge | leniency | why |
    |---|---|---|
    | is the cartridge `rooms.json` was recorded on | **none** | the knowledge base describes these bytes; a mismatch is a regression |
    | is a *recognised* second cartridge (`matched=True`, different md5) | yes, reported | rooms.json is a walk of a different overworld; 53/98 is the right answer to that question |
    | is **unrecognised** (`matched=False`) | **none** | nothing says these bytes are a different game, so nothing licenses a mismatch |

    That third row is the one that was reported as the headline defect, and it is why leniency is
    not simply "any cartridge but stock". One flipped byte at `ow_col_dir` is not a different game:
    it is this game's tables with one entry corrupted, decoded through the stock offsets, matching
    49 of 98. A validator that exits 0 on that is not lenient, it is broken. `matched=False` means
    "I do not recognise this cartridge", which is a reason to *distrust* the decode, not to wave it
    through.

    The middle row is the genuinely delicate one. `knowledge/rooms.json` was recorded by walking
    stock's overworld, so for Redux it is not a stale oracle for a broken decoder - it is a
    different map, and 53 of 98 is the correct answer to "which of stock's 98 walked screens does
    Redux's overworld match". Gating on that would be a permanently red gate, and a permanently red
    gate gets skipped, which is the failure this project keeps paying for. `ZELDA_REQUIRE_REDUX=1`
    turns it into a hard failure on a machine that holds the second cartridge: the same device
    `testing/test_owmap_conformance.py` uses, and how "the gate is deliberately lenient here" stops
    being indistinguishable from "the gate is broken".

    The exit code is `exact != n` wherever leniency is not earned. No threshold: "every walked
    screen decodes" is the claim `rooms.json` supports, and a tolerance would be a number nobody
    chose.
    """
    prof = _profile.active()
    n, exact, diffs = check()
    print(prof.describe())
    print(f"{n} walked overworld screens, {exact} decode exactly")
    for key, k, sample in diffs:
        print(f"   {key}: {k} cells differ, e.g. " + ", ".join(f"(r{r},c{c}) seen {a:02x} decoded {b:02x}" for r, c, a, b in sample))
    if exact == n:
        return 0

    kb_md5 = rooms_kb_md5()
    same_walk = prof.md5 == kb_md5
    print(f"\n{n - exact} of {n} screens do not decode against knowledge/rooms.json, "
          f"which was recorded on {kb_md5[:12] + '...' if kb_md5 else 'a cartridge this repo does not name'}")

    if same_walk:
        print(f"  FAIL: this IS the cartridge rooms.json was recorded on "
              f"({kb_md5[:12]}...), so a walked screen no longer decoding is a regression.")
        return 1

    if not prof.matched:
        # UNRECOGNISED. Nothing here says these bytes are a different game, so nothing licenses 49
        # of 98. This is the case the whole gate was added for.
        print(f"  FAIL: {prof.md5[:12]}... is UNRECOGNISED - no GEOMETRY row, so this decode is the\n"
              f"  stock geometry over unknown bytes. An unrecognised cartridge is a reason to "
              f"distrust\n  the decode, not a reason to wave it through; see zelda/profile.py.")
        return 1

    if os.environ.get("ZELDA_REQUIRE_REDUX") == "1":
        print(f"  FAIL: ZELDA_REQUIRE_REDUX=1 and rooms.json does not describe this cartridge.")
        return 1

    # The expected case, said out loud rather than left as an unexplained 0.
    print(f"  not gated, and this is expected: rooms.json was recorded by walking a DIFFERENT "
          f"cartridge\n  ({kb_md5[:12]}...) and this is {prof.md5[:12]}... "
          f"({Path(prof.path).name}), which has geometry of its own.\n"
          f"  {n - exact} screens genuinely differ and {exact} genuinely match - the second "
          f"cartridge changed\n  half the layout descriptors. Set ZELDA_REQUIRE_REDUX=1 on a "
          f"machine that holds it to insist\n  on the number. The fix is to walk THIS cartridge's "
          f"overworld into rooms_redux.json,\n  not to change the decoder - see journal/50.")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(_gate())
