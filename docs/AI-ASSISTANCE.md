# Record of AI assistance

Required by the Final Project brief: material AI assistance, validation work,
rejected or revised outputs, and known limitations. Kept current as the build
proceeds. The Solution Design Report carries the summary; this file carries the
detail.

## Boundaries in force

From §8.5 of the Solution Design Report.

**Permitted** — proposing component code, test scaffolding, schema drafts,
interface stubs and documentation; explaining failures; drafting the
deterministic comparison logic in A6; reviewing code against the requirements.

**Not permitted** — authoring the answer key; real client material or protected
health information in any prompt; accepting generated code that crosses the
disposition boundary without line-by-line human review.

## Log

### Step 1 — seeded corpus

**Model-drafted.** The three demand letters and all 25 exhibit files in
`corpus/`. The deterministic segmentation rule and the `statements.tsv` files
derived from it. `PLANTING-LOG.md`. The key templates `key-statements.csv` and
`key-defects.csv` — structure and statement text only, with every judgment
column left empty.

**Human-authored.** The answer key itself: every value in the `classification`,
`support`, `exhibit`, `page` and `passage` columns, and every row of
`key-defects.csv`.

**Decisions taken against the draft.** _(to be completed as the key is authored
— record here anything in the corpus that turned out wrong, ambiguous, or
different from what the planting log claims.)_

**Known limitation.** The corpus letters are written one sentence per line so
that segmentation is deterministic and the key can be authored against stable
identifiers. A production system would need real sentence segmentation. This is
a simplification of the prototype, not of the design, and it is recorded in
`corpus/README.md`.

### Steps 2-4 - register, examination record, access control, intake and registry

**Model-drafted.** `throughline/model.py`, `audit.py`, `access.py`,
`register.py`, `registry.py`, `intake.py`, and the three test modules covering
them.

**Reviewed line by line, per §8.5.** `register.py`, because it carries the
disposition boundary. The rule that only a named human may dispose is not
enforced by a check inside a method that a later edit could remove; it is
enforced by giving pipeline stages a `CandidateWriter` that has no disposition
method at all, and `DispositionWriter` refusing construction with a
non-human actor. A reviewer checks P-1 by asserting an absence.

**Decisions taken against the draft.**

- The first draft of `registry.py` declared `_matters` as a class attribute,
  which would have shared matter bindings across every registry instance in the
  process and silently defeated the cross-matter isolation NFR-08 depends on.
  Moved to instance state.
- `E12_pt_bill_corrected.txt` was renamed to `E93_` during this step. The
  original name collided with indexed Exhibit 12 — the discharge summary that
  is deliberately absent — so the corrected bill would have been read as the
  missing exhibit arriving. Two distinct planted defects would have cancelled
  each other out.
- A `.gitattributes` was added forcing LF endings. FR-01 records a content hash
  per exhibit and the duplicate check compares those hashes; without it the
  corpus would hash differently on Windows and Linux and the determinism
  evidence for V8 would depend on the checkout rather than on the code.

**Known limitation.** `page_count` is derived from line count, which is
meaningless for these short text fixtures and is recorded only so the field
exists. Real pagination is out of scope for the prototype.

### Steps 5-12 - analysis, review, report composition, release gate

**Model-drafted.** `compare.py`, `adapters.py`, `analyse.py`, `guard.py`,
`config.py`, `report.py`, `gate.py`, `workbench.py`, `harness.py`,
`pipeline.py`, `evidence.py`, `money.py`, and the four test modules covering
them.

**Reviewed line by line, per §8.5.** `register.py` and `workbench.py`, because
between them they carry the disposition boundary.

**Defects found and corrected during the build.**

- The passage locator originally required a figure to match before proposing a
  passage. That turned every transposed amount into a false absence - the
  precise opposite of the finding the capability exists to produce. Locating
  the subject and comparing the figures are different jobs and belong in
  different stages.
- The locator scored statements against isolated lines, so short lines from
  unrelated exhibits won on incidental overlap. Replaced with exhibit-first,
  line-second selection.
- The tokenizer kept trailing punctuation, so `2026.` and `2026` were distinct
  tokens and a year at the end of a sentence could carry a false match alone.
- S3 refused the integrity report, because the scope notice contains the phrase
  "negotiating position" while describing what the system will not produce. A
  safety control firing on its own disclaimer is as much a defect as one that
  is too loose. S3 now screens what A9 generates, not the module's constants.
- The evidence generator sealed the examination record before composing the
  report, and the seal correctly refused the write. The ordering was wrong, not
  the control.
- The refusal suite initially caught only 6 of its own 12 prompts. The patterns
  were written for the phrasings I had imagined rather than the ones in the
  suite.

**The design change that came out of running it.** The specification gave a
checkable assertion two outcomes: a located passage, or an absence finding. In
practice a third case dominates - a match that is real but weak. Reporting it
as support would assert something the evidence does not carry; reporting it as
absence would be false. An abstention band was added, and the statement is
reported uncertain with the proposed passage attached. This is how V2 is held
structurally rather than by tuning a threshold until the corpus happens to
pass, and it is recorded in the report as a change to the design.

**Not generated.** The answer key. Accuracy remains unmeasured and the release
gate refuses on that basis.
