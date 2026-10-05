#!/usr/bin/env bash
# zelda.sh - pick a run and launch it, with honest estimates for each.
#
#   ./zelda.sh          list everything
#   ./zelda.sh 1        run milestone 1 (foreground, seconds)
#   ./zelda.sh 3        run milestone 3 (searched; 4 scouts by default)
#   ./zelda.sh verify   replay the shipped 37:02 run and check its RAM fingerprint
#   ./zelda.sh dragon   replay the Gleeok run and check its RAM fingerprint
#   ./zelda.sh watch    watch the shipped 37:02 run realtime, with sound
#   ./zelda.sh plan 300 let the route planner search for 300s
#   ./zelda.sh help     this list
#
# Frame counts and wall-clock figures are MEASURED on this machine, not guessed.
# Every "verified" run replays from power-on in a fresh emulator and compares a
# SHA-1 of all 2 KB of RAM before reporting success. A run that reports MATCH has
# been proved deterministic; one that reports a mismatch has not.
#
# The fingerprint each verify key checks against is read out of that run's own
# runs/<name>/VERIFICATION.txt at the moment it is needed, so the run's record is
# the only copy of its own number. There were two verified runs until 2026-10-05
# and only one key; the Gleeok run's command lived in prose in DRAGON-RUN.md, and
# `./zelda.sh verify` - the documented way to replay run6 - was itself broken by
# `set -u` before it reached a frame. Both are why the keys resolve from a table.
# testing/test_zelda_keys.py checks the wiring without launching anything.
#
# Long runs are detached with setsid on purpose. A background job of a shell
# that waits on it gets its whole process group killed when that shell goes away,
# which looks exactly like the emulator crashing - see FINDINGS.md section 3.2.
set -uo pipefail

# Recorded before the cd, so a detached watch can re-invoke THIS script by path and resolve the
# same run to the same inputs and fingerprint. See the `w|watch|watch-dragon` case.
SELF="$(realpath "$0")"

cd "$(dirname "$SELF")"

# BizHawk's ffmpeg video writer never reaches the Lua bridge under Mono, so every
# runnable thing here turns recording off. See FINDINGS.md section 3.1.
export ZELDA_RECORD=0
SCOUTS="${ZELDA_SCOUTS:-4}"
LOGS="${TMPDIR:-/tmp}/zelda"

# name|description|frames|game time|wall|kind
#   kind: quick = seconds, searched = foreground minutes, long = detached,
#         tool = no emulator, named = keyed by its own name
#   A `replay` kind is verified against a named run: the fingerprint comes out of that run's own
#   VERIFICATION.txt rather than being written here, so a run's record is the only place its
#   fingerprint lives and adding a run is a file rather than an edit to this script.
CATALOGUE=$(cat <<'EOF'
milestone1|Sword out of the start cave, and back out again|1,043|0:17|~5 s|quick
milestone2|Add the overworld walk: sword, then into Level 3|2,978|0:50|~7 s|quick
milestone3|Clear Level 3 and take the Triforce piece|12,191|3:23|~9 m|searched
verify|Replay the shipped 37:02 run and check its RAM fingerprint|136,526|37:52|~4 m|replay
dragon|Replay the Gleeok run and check its RAM fingerprint|60,589|16:49|~4 m|replay
watch|Watch the shipped run in realtime, with sound|136,526|37:52|~38 m|long
watch-dragon|Watch the Gleeok run in realtime, with sound|60,589|16:49|~17 m|long
plan|Model dungeon orders and their cost - no emulator needed|-|-|90-150 s|tool
fullgame|Search the whole game from power-on (341 segments)|136,526|37:52|~4.5 h|long
panel|The video's reasoning panel, on a real frame - no video|varies|varies|~2 m|named
EOF
)

# The verified runs, by NAME. Each fingerprint is read out of the run's own record at the moment it
# is needed, so there is exactly one copy of each and it is the one written by the replay that
# produced it. That matters more than it looks: a fingerprint is a claim about specific BYTES as
# well as specific inputs, and a second copy in a shell script is a second thing to forget.
#
# `verify` was run6's alone until 2026-10-05, when the Gleeok run - the one this project's own
# runs/gleeok_dragon/VERIFICATION.txt calls the real achievement - had no key at all and its working
# command lived in prose in DRAGON-RUN.md, where nobody looks when they want to replay a run.
declare -A RUN_INPUTS=(
    [verify]="runs/run6/inputs.txt"
    [verify_record]="runs/run6/VERIFICATION.txt"
    [dragon]="runs/gleeok_dragon/inputs.txt"
    [dragon_record]="runs/gleeok_dragon/VERIFICATION.txt"
)
declare -A WATCH_INPUTS=(
    [watch]="runs/run6/inputs.txt"
    [watch_record]="runs/run6/VERIFICATION.txt"
    [watch-dragon]="runs/gleeok_dragon/inputs.txt"
    [watch-dragon_record]="runs/gleeok_dragon/VERIFICATION.txt"
)

# ZELDA_SH_DRY_RUN=1 makes every run branch print the command it would run instead of running it.
# It exists so `testing/test_zelda_keys.py` can check that the keys are wired to the right run and
# the right fingerprint without launching BizHawk - this suite is emulator-free and a test that
# quietly needed one would be the first of its kind here. It prints rather than executes, so it is
# not a way to skip work by accident.
DRY_RUN="${ZELDA_SH_DRY_RUN:-}"

dry() { # dry <what would be run>
    if [[ -n "$DRY_RUN" ]]; then
        printf '%s\n' "DRY RUN would execute: $*"
        return 0
    fi
    return 1
}

# The sha1 of work RAM the named run ended on, read from its own record. `sha1` appears there as
# the second field of "  ram sha1 <40 hex>", which is how `replay.verify()` prints it.
fingerprint_of() { # fingerprint_of <VERIFICATION.txt>
    grep -oE 'ram sha1 [0-9a-f]{40}' "$1" | head -1 | awk '{print $3}'
}

# The replay itself, as text, so `run_one`'s dispatcher can name it in a dry run and the branch
# below can run it - one copy, because a dry run that printed a DIFFERENT command from the one
# that runs would be worth nothing.
# `__verify <inputs> <sha1>` is the hidden subcommand `./zelda.sh dragon` and `./zelda.sh verify`
# both run. It exists so a dry run prints a command a person could copy and paste - not a blob of
# python inside a %q-escaped string - and so the replay body is one copy of ordinary Python rather
# than a heredoc quoted into an argv entry.
__verify() { # __verify <inputs.txt> <expected sha1>
    python3 -u -c '
import sys
from pathlib import Path
from zelda import replay

inputs, want = sys.argv[1], sys.argv[2]
print("replaying", inputs, "from power-on in a fresh emulator...")
_, fp = replay.verify(Path(inputs), want)
raise SystemExit(0 if fp == want else 1)
' "$1" "$2"
}

menu() {
    cat <<'EOF'

  AI plays The Legend of Zelda (NES) - BizHawk harness

  Frames are NES frames at 60.0988 Hz. "game" is what the run is worth; "wall"
  is how long it takes here. Both measured on this machine, not estimated.

EOF
    local n=0 name desc frames game wall kind key
    while IFS='|' read -r name desc frames game wall kind; do
        # A short row would silently inherit the previous row's key - which is how
        # `plan` ended up listed as [w] and would have launched the wrong run.
        if [[ -z "${kind:-}" || -z "${name:-}" ]]; then
            echo "  !! malformed catalogue row: $name" >&2
            return 1
        fi
        n=$((n + 1))
        case "$kind" in
            quick|searched) key="$n" ;;
            tool)           key="p" ;;
            named|replay)   key="$name" ;;
            long)           key="$name" ;;
            *) echo "  !! unknown kind '$kind' for $name" >&2; return 1 ;;
        esac
        printf '   %-4s %-11s %-54s %8s  %6s  %7s\n' "[$key]" "$name" "$desc" \
            "$frames" "$game" "$wall"
    done <<<"$CATALOGUE"
    usage
}

usage() {
    cat <<'EOF'

  HOW TO RUN
   ./zelda.sh <key>          run it. 1 2 3 4 = the milestones and verify(run6).
                             p = plan, watch = watch, fullgame = the long search.
   ./zelda.sh <name>         same thing by name, e.g. ./zelda.sh milestone3
   ./zelda.sh verify         replay run6 from power-on, check its fingerprint
   ./zelda.sh dragon         replay the Gleeok run, check ITS fingerprint
   ./zelda.sh watch-dragon   watch the Gleeok run realtime, with sound
                             Each reads the fingerprint from its run's own
                             runs/<name>/VERIFICATION.txt, so a run's record is
                             the only copy of its number.
   ./zelda.sh plan [secs]    let the route planner search longer (default 90)
   ./zelda.sh panel [name] [frame ...]
                            the reasoning panel on a real frame, rendered
                            without video. name = a run with logs
                            (milestone3, fullgame). default 4 frames

  FLAGS - pass these after the run, or set the variable
   --seconds S     watch   stop after S seconds of realtime playback
   --from N        watch   emulate the first N frames unthrottled, then watch
   --no-sound      watch   play it silent
   ZELDA_SCOUTS=k  m3      scout emulators for the searched runs (default 4).
                             K scouts run ~K attempts in the time of one.
   ZELDA_RECORD=0  all     already forced on by this script. BizHawk's ffmpeg
                             writer never reaches the bridge under Mono.
   ZELDA_ROM=path  all      use a cartridge somewhere else (see roms/README.md)
   ZELDA_BIZHAWK_DIR=dir    point at a different emulator install

  EXAMPLES
   ./zelda.sh 3                       milestone 3, 4 scouts, ~9 min
   ZELDA_SCOUTS=6 ./zelda.sh 3         same with 6
   ./zelda.sh watch --seconds 300     first five minutes, realtime, with sound
   ./zelda.sh watch --from 40000      skip ahead quietly, then watch from there
   ./zelda.sh plan 300                hunt for a dungeon order for 5 minutes
   ./zelda.sh fullgame                the real search; detached, logs to /tmp/zelda

  Long runs (watch, fullgame) are detached with setsid and log to
  /tmp/zelda/<name>.log - tail -f it. They are NOT stopped by closing this shell.

  Specced in RUN-IDEAS.md but NOT built yet:
    route5      Gleeok (Level 4) then Level 1 - the reverse of run6's order.
                Legal: Gleeok needs the White Sword, not the bow, and 5 hearts
                is reachable without L1. Stops at 14:06 in-game, ~1.6 h search.

EOF
}

detach() { # detach <logfile> <cmd...>
    local log="$1"; shift
    mkdir -p "$LOGS"
    setsid nohup "$@" >"$log" 2>&1 < /dev/null &
    disown
    echo
    echo "  running detached. log: $log"
    echo "  follow:  tail -f $log"
}

confirm() { # confirm <minutes>
    local a
    read -r -p "  about $1. run it? [y/N] " a
    [[ "$a" == [yY] ]]
}

run_one() { # run_one <name> [extra args...]
    local name="$1"; shift
    # A dry run resolves first and never runs. `run_one` is a FUNCTION, so it can do the second
    # thing a top-of-function guard cannot: resolve the run, print the command it resolved to, and
    # then return without executing anything. A guard at the top would have to print the bare run
    # name and nothing else, which is exactly the information a caller wants.
    #
    # The guard covers EVERY name in the catalogue, not just the ones this repository's test
    # inspects. A dry run that guarded only `verify` and `watch` is a trapdoor: running the test
    # that asserts `./zelda.sh milestone1` is wired up LAUNCHED AN EMULATOR and replayed 1,463
    # frames, which is precisely what an emulator-free suite must never do. It happened while
    # writing testing/test_zelda_keys.py and is the reason this is one `case` over the catalogue
    # rather than a `dry` call per branch.
    local resolved=()      # the argv a real run would get, filled in below
    local info=()          # what to print about it
    case "$name" in
        verify|dragon)
            local inputs="${RUN_INPUTS[$name]:-}"
            local record="${RUN_INPUTS[${name}_record]:-}"
            if [[ -z "$inputs" || -z "$record" ]]; then
                echo "  !! no inputs/record registered for '$name'" >&2
                return 1
            fi
            if [[ ! -f "$record" ]]; then
                echo "  !! no record at $record for '$name'" >&2
                return 1
            fi
            local want
            want="$(fingerprint_of "$record")"
            if [[ -z "$want" ]]; then
                echo "  !! $record has no 'ram sha1 <40 hex>' line for '$name'" >&2
                return 1
            fi
            info=("run:     $name  ($inputs, $(wc -l < "$inputs" | tr -d ' ') frames)"
                  "expect:  $want   (from $record)")
            # The paths and the fingerprint as separate argv entries, so a dry run prints them
            # readably rather than inside one %q-escaped blob of embedded python.
            resolved=(python3 -u "$SELF" __verify "$inputs" "$want")
            ;;
        watch|watch-dragon)
            local inputs="${WATCH_INPUTS[$name]:-}"
            local record="${WATCH_INPUTS[${name}_record]:-}"
            if [[ -z "$inputs" || -z "$record" ]]; then
                echo "  !! no inputs/record registered for '$name'" >&2
                return 1
            fi
            if [[ ! -f "$record" ]]; then
                echo "  !! no record at $record for '$name'" >&2
                return 1
            fi
            local want
            want="$(fingerprint_of "$record")"
            if [[ -z "$want" ]]; then
                # Not watched unverified. An empty --expect means watch_run.py SKIPS the
                # fingerprint check, which for a key named after a verified run is the wrong
                # default to fall into.
                echo "  !! $record has no 'ram sha1 <40 hex>' line for '$name'" >&2
                return 1
            fi
            resolved=(python3 -u watch_run.py --inputs "$inputs" --expect "$want" "$@")
            ;;
        milestone1|milestone2|milestone3|plan|panel|fullgame)
            resolved=("$name" "$@")
            ;;
        *)
            echo "unknown run: $name" >&2
            return 2
            ;;
    esac

    if [[ -n "$DRY_RUN" ]]; then
        local line
        for line in "${info[@]+"${info[@]}"}"; do echo "  $line"; done
        printf 'DRY RUN would execute:'
        printf ' %q' "${resolved[@]}"
        printf '\n'
        return 0
    fi

    case "$name" in
        milestone1) python3 -u milestone1.py "$@" ;;
        milestone2) python3 -u milestone2.py "$@" ;;
        milestone3) ZELDA_SCOUTS="$SCOUTS" python3 -u milestone3.py "$@" ;;
        verify|dragon) __verify "${RUN_INPUTS[$name]}" \
            "$(fingerprint_of "${RUN_INPUTS[${name}_record]}")" ;;
        watch|watch-dragon) python3 -u watch_run.py --inputs "${WATCH_INPUTS[$name]}" \
            --expect "$(fingerprint_of "${WATCH_INPUTS[${name}_record]}")" "$@" ;;
        *) echo "unknown run: $name" >&2; return 2 ;;
    esac
}

case "${1:-}" in
    ""|list) menu ;;
    # Hidden: what `verify` and `dragon` actually run. Not in the menu, not a documented key - it
    # takes an inputs path and a fingerprint rather than a run name, so calling it directly means
    # typing both by hand. It is here so a dry run can print a copy-pasteable command.
    __verify) __verify "$2" "$3" ;;
    help|-h|--help) usage ;;
    1) run_one milestone1 ;;
    2) run_one milestone2 ;;
    3) run_one milestone3 ;;
    4) run_one verify ;;
    p) shift || true; run_one plan "${1:-90}" ;;
    w|watch|watch-dragon)
        # `watch` is reached as `w`, as `watch`, or as `watch-dragon`, and the remaining arguments
        # are watch_run.py's flags. Only consume $1 as the run name when it IS one, so
        # `./zelda.sh watch --seconds 300` does not read `--seconds` as a run.
        run=watch
        case "${1:-}" in
            watch|watch-dragon) run="$1"; shift ;;
        esac
        # Honour the answer. Without the check, a non-interactive stdin reads EOF,
        # `[[ y == [yY] ]]` is false, and the run starts anyway - which is how a
        # 38-minute watch launches itself because nobody was there to answer.
        # The minutes are the run's own, read from the catalogue, so the dragon run is not asked
        # about as a 38-minute wait when it is 17.
        case "$run" in
            watch-dragon) mins=17 ;;
            *)            mins=38 ;;
        esac
        if [[ -n "$DRY_RUN" ]]; then
            run_one "$run" "$@"
        elif confirm "$mins minutes"; then
            # Detached through this same script rather than by re-deriving the run's inputs here:
            # one place resolves the run to a path and a fingerprint, so the detached watch and
            # the foreground one cannot drift apart.
            detach "$LOGS/${run}.log" bash "$SELF" "$run" "$@"
        else
            echo "  cancelled."
        fi ;;
    f|fullgame)
        shift || true
        # The dry-run guard again: `fullgame` and `watch` bypass `run_one` and detach themselves,
        # so they need their own. Without it, `confirm` reads EOF, answers no, and prints
        # "cancelled." - which is not a dry run, it is a key that quietly does nothing under test.
        if [[ -n "$DRY_RUN" ]]; then
            run_one fullgame "$@"
        elif confirm "4.5 hours"; then
            detach "$LOGS/fullgame.log" bash run_until.sh "logs/run_until.log" "${1:-40}" "$@"
        else
            echo "  cancelled."
        fi ;;
    milestone1|milestone2|milestone3|verify|dragon|plan|fullgame|panel)
        # The NAME is still $1 here - the shift that drops it comes next, and `${1:-}` on the way
        # in is what keeps `set -u` quiet for `./zelda.sh` with no argument at all.
        run_one "${1:-}" "$@" ;;
    *) echo "unknown selection: ${1:-}   (try ./zelda.sh for the list)" >&2; exit 2 ;;
esac
