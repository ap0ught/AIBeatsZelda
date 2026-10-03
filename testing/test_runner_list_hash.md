# `test_runner_list_hash.py`

Can a route change launder an old input prefix into a new run? The gate says no. This says so, or says why.

    python3 testing/test_runner_list_hash.py

`zelda/runner.py:298-301` is the single check standing between "the route was edited yesterday"
and "the run silently spliced two routes together". `knowledge/rerun_findings.json:102-103`
calls the silent splice *"the single highest-risk item in the re-run"*, and the reason it is
not caught downstream is stated in the same two lines:

    the hybrid log is internally consistent, so the power-on replay still MATCHes -
    verification will NOT catch it.

That is the property that makes this worth a test file. Everything else in the harness either
crashes or mismatches when it is wrong. This failure is a green suite, a MATCH, and a run that
is not the run anyone believes they are watching. The gate is four lines:

    if self.list_hash and d.get("list_hash") != self.list_hash and not self.allow_legacy:
        self.log(f"checkpoint '{name}' belongs to a different segment list "
                 f"({d.get('list_hash', 'unstamped')} != {self.list_hash}); refusing to resume")
        return None

Three conditions ANDed, and each of them is a way to be wrong in a different direction:

  * `self.list_hash` - empty string means the check is OFF. `Run.list_hash` is a *class*
    attribute (`:265`), so a `Run` nobody stamped silently accepts every checkpoint ever written.
  * `d.get("list_hash") != self.list_hash` - the comparison itself. It must be `!=`, and it must
    read the checkpoint's own field rather than something derived.
  * `not self.allow_legacy` - the documented escape hatch (`--allow-legacy`), which has to
    actually resume rather than merely log, or it is a flag that lies.

And the refusal has to do more than return None: it must leave MAIN at power-on. If the refusal
path had already loaded the state or adopted the old input prefix and *then* returned None, the
caller that checks the None would still be holding a laundered log. So every refusal check below
asserts on `main.inputs` and `run.done` as well as on the return value, and one check asks the
question a `!=` inverted to `<=` cannot answer.

Thirteen checks, each printing the number or the string it established:

  A. 1. the stamp is sha1(names in order)[:12]                    7. the mismatch is refused, and the
     2. ...names and ORDER only: tries and policy identity are        message names checkpoint, old
        not in it (5 permutations)                                     hash and current hash
     3. a reordering changes it; an insertion does too           8. UNSTAMPED is refused, not
  B. 4. save -> resume round-trips done, inputs and state             treated as a match ('unstamped')
     5. one renamed segment invalidates EVERY checkpoint           9. allow_legacy really resumes
     6. an unstamped Run has the check off - the documented       10. list_hash == "" disables it
        other direction                                       11. a refusal leaves MAIN at power-on:
                                                                     inputs [], done [], no load()
  C.                                                            12. latest_checkpoint SKIPS a
       7. refusal, by return value AND by what it left behind        mismatched one and finds an
       8. unstamped refused                                          older matching one; None if all
       9. allow_legacy resumes                                    13. corrupt meta: latest_checkpoint
      10. "" disables the check                                       skips it, resume() RAISES - and
                                                                     backprop() declines rather than
                                                                     rewinding

WHAT IT DOES NOT CLAIM.

* **No emulator, no ROM, no real run.** Every fact here is a JSON file on disk and a fake `main`
  with four methods. That is not a limitation to apologise for: this gate's entire job happens
  before any state is loaded, so a real emulator could only add the risk of the test booting one.
  What is NOT established is that `fullgame.py` passes the right `segs` to `stamp_segment_list`,
  or that `route5.py`'s list and `fullgame.py`'s list ever agreed - those are two different
  mechanisms and only the first is a cache key.

* **The gate cannot tell "route changed" from "checkpoint written by an older build".** Both are a
  hash mismatch and both are refused. That is the intended fail-closed shape, but it means a
  checkpoint stamped by a previous commit is unreachable without `--allow-legacy`, and nothing in
  the message says which of the two happened. Check 7 asserts the message names the two hashes,
  which is what makes the difference diagnosable by hand; it does not assert the message says
  which side is which.

* **The `resume() -> None` data-destruction story is about the CALLER, and the caller is not
  exercised here.** `knowledge/rerun_findings.json:103` records that a `None` from `resume()`
  "silently no-ops into run.finish() with an empty log and overwrites fullgame.inputs.txt,
  .events.txt and .bk2 with a zero-frame run". Read as of the code in this tree, that is no
  longer true: `fullgame.py:3089` and `fullgame.py:3112` both check the None and `return`
  without finishing. Check 11 pins the half of it that IS in `zelda/` - a refusal leaves the log
  empty, which is what made the old bug a zero-frame overwrite - and neither file's control flow
  is executed here, so the claim that the data loss cannot happen today is a reading of
  `fullgame.py`, not a measurement. `runner.backprop()` is the third caller and IS tested (check
  13).

* **A checkpoint that is refused is not deleted, not archived, and not marked.** It stays in
  `logs/checkpoints/` and every later `latest_checkpoint()` re-refuses it, every time, forever.
  Nothing here says that is wrong. It is the fail-closed reading taken literally.

* **Check 1 pins a 12-character hex prefix of a sha1, which is a truncation and therefore a
  collision surface.** 48 bits. With one segment list per day of work that is not a practical
  concern, and `stamp_segment_list`'s own docstring says names and order only, on purpose. What
  is pinned is that the *current* construction is what it is, so a change to 16 chars or to md5
  is visible here rather than silent.

* **The assert-on-message checks fail closed against a shortened message.** A "cleaner" refusal
  that dropped the hashes would still refuse to resume and would still protect the run - and it
  would fail checks 7 and 8 here. That is intentional: the message is the only artefact a person
  debugging a refused resume ever sees, and `knowledge/rerun_findings.json` is the argument for
  writing down *why*.

Run:  python3 testing/test_runner_list_hash.py

---

    python3 testing/test_runner_list_hash.py          # any cwd; the bootstrap chdirs to the repo root

## What it touches

- nothing at runtime; it exists to be read, or to be applied once
- writes a file

---

*Generated by `testing/make_doc.py` from the script's own docstring and code. Regenerate with `python3 testing/make_doc.py`; do not hand-edit - `git log` on this file says when.*
