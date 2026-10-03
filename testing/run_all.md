# `run_all.py`

One command for the suite: every `testing/test_*.py`, each in its own process, with a real exit code.

    python3 testing/run_all.py            # every test_*.py in testing/
    python3 testing/run_all.py --list     # the files and nothing else
    python3 testing/run_all.py test_runner_trim.py test_convergence.py
    python3 testing/run_all.py -j 4       # four at a time

Exits 0 only if every file exits 0.

WHAT THIS EXISTS FOR. `.githooks/pre-commit` runs exactly one thing:

    python3 testing/make_doc.py --check

so the twenty-odd test files in this directory are twenty-odd hand-typed commands that nothing
runs. The `.githooks/pre-commit` header says so itself: "If this check has to be enforced rather
than offered, it belongs in CI, which runs for every clone and every push with no setup step." This
is not CI - it is the smallest thing that gives one command and one exit code - but it is the
thing a person can run before a commit and the thing `run_until.sh` could call.

FOUR RULES, and each of them is there because the failure it prevents is one this suite has already
shipped.

1. **A FRESH PROCESS PER FILE.** These are scripts, not a framework: each one mutates module-level
   state and most of them `os.chdir` to the repo root at import. `test_search_machinery.py:51`
   leaves `search.CONVERGE[0] = False` behind, and every file redirects `runner.CKPT_DIR`,
   `runner.STUCK_PATH` and friends to `/tmp`. Import them all into one interpreter and file N sees
   file N-1's globals and file N-1's working directory. That is not a hypothetical: it is the reason
   `testing/test_convergence.py` had to save and restore eight dials even though each test file is
   meant to be its own process. Running them in one process would be a suite whose result depends
   on alphabetical order, which is the failure nobody notices until it costs an afternoon.

2. **AN IMPORT ERROR IS A FAILURE, NOT A SKIP.** If a file cannot be imported, the subprocess
   exits 1 with a traceback and that is reported as a failure, with the traceback printed. There is
   no `try/except` around a run anywhere in this file that lets a file be quietly passed over, and
   there is deliberately no "skip unless ZELDA_SOMETHING" path: `test_owmap_conformance.py` and
   `test_owroute_cartridge.py` each handle a missing second cartridge inside themselves, loudly,
   and that is where a conditional belongs - in the test that has something to say about it, where
   the reason is visible, not here where it would be invisible.

3. **A FAILING FILE'S OUTPUT IS PRINTED IN FULL.** Not the last line, not a summary: the whole
   captured stdout and stderr, under a rule, so that the assertion that fired and the line above it
   are both there. A runner that prints "test_x.py FAILED" and nothing else sends the reader back
   to a terminal, and a runner that prints only the last line throws away the traceback.

4. **THE COUNTS ARE COUNTS.** Collected, passed, failed, and the exit code of each file are all
   printed, and the number of files is asserted against the number of files discovered - so a glob
   that matched nothing is a failure here rather than a cheerful "0 tests, all green". A suite that
   exits 0 having run nothing is the exact shape of failure this project keeps running into, and
   this file refuses to be it.

WHAT IT DOES NOT CLAIM.

* **It does not know what a check MEANS.** Each file prints its own facts; this one only counts
  files and forwards their output. There is no "N tests passed" in the sense of a framework's test
  count, because these files are not a framework and do not report one - hence "collected" and
  "passed" below mean files, and the file says so.

* **A zero exit code from a file means every `assert` in it held**, because these are scripts and a
  failed assert raises `AssertionError` out of module scope. It does NOT mean the file exercised
  the code it claims to: a file whose asserts are all inside a loop that never runs exits 0 having
  asserted nothing. `testing/test_profile.py:136` shipped one of those
  (`keys = {k[0] for k in owmap.cells.__wrapped__ and [] or []}`) and the commit that removed it is
  titled "a test that could not fail stops being the evidence for the thing it claims". This runner
  cannot detect that, and does not pretend to; the defence is a test file's own fail-check.

* **`-j` interleaves output.** Parallel runs print a file's output when it finishes, so two files
  finishing together have their blocks in completion order. Single-threaded (the default) output is
  in file order.

* **`--timeout` is off by default, and a file that hangs hangs this.** The flag exists and is
  wired to `subprocess.run(timeout=...)`; a file that runs out is reported as `TIMEOUT` with the
  partial output it managed to print and counted as a failure, never a skip. It is 0 by default
  because the slowest file here is `test_owroute_cartridge.py` at about a minute and a machine four
  times slower would turn a real pass into a false failure, which is worse than a hang nobody
  expected. `--timeout 300` is the number to reach for on a slow machine.

* **It does not run `make_doc.py --check`.** That is the pre-commit hook's job and it is a
  different kind of check - a content comparison over generated files, not a behavioural test - and
  mixing them would mean one command that fails for two unrelated reasons.

---

    python3 testing/run_all.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
