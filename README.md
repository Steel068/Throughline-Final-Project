# Throughline

**Assertion-to-exhibit traceability for personal-injury demand packages.**

Every factual statement in a demand letter is supposed to trace to a passage in
an attached exhibit. Nothing in a law office records whether it does.

Throughline takes a drafted demand package — the letter and its exhibit set —
and reports, for every statement in that letter, whether it is supported by an
attached exhibit, which passage supports it, and what could not be established.
It proposes; people decide. It does not draft, assess whether evidence is
sufficient, value a claim, or comment on an offer. Its claims are about whether
two texts correspond, never about the case.

CEN 4010, Principles of Software Engineering — Florida Atlantic University.
Final Project. Author: Mark Cunningham.

---

## Why this exists

A mid-size personal-injury office assembles roughly thirty demand packages a
month. A paralegal drafts the letter by reading back through several hundred
pages of medical records, bills, and correspondence, then checks the letter
against those exhibits by hand, under deadline. The attorney reviews and signs —
but spot-checks rather than verifies, because volume permits nothing else.

The link between a statement and the passage supporting it exists only in the
memory of whoever last read both. When that person stops reading, it is gone.
And because nothing counts defects, the office cannot say how often one reaches
a carrier. A failure that cannot be measured cannot be managed.

The full problem analysis, requirements baseline, architecture, and design are
in the Solution Design Report. This repository is the prototype that implements
a bounded slice of it and produces evidence about its own behavior.

## Architecture in one page

Nine pipeline stages and four shared controls. Two commitments shape it.

**Proposal and decision are separate.** Stages A1 through A7 create and hold
candidate information. Only A8 may write a disposition, and only with a named
human actor. No pipeline stage has an interface that writes one, so the rule is
structural and therefore testable rather than merely asserted.

**Generative and deterministic work are separated.** A3 and A4 use a model and
carry model risk. A6 uses none: a mismatch between `$4,820` in a letter and
`$4,280` in the bill it cites is a string comparison; a specials total that does
not equal the sum of its lines is arithmetic. Those findings are reproducible,
survive a model change, and need no confidence value.

| | Stage | Kind |
|---|---|---|
| **A1** | Package intake and registration | |
| **A2** | Exhibit registry | |
| **A3** | Segmentation and classification | generative |
| **A4** | Passage location | generative |
| **A5** | Search record | |
| **A6** | Comparison and exception checks | deterministic |
| **A7** | Assertion and finding register | |
| **A8** | Review workbench — paralegal and attorney views | human |
| **A9** | Report composition and handoff | generative |
| **S1** | Access control | shared |
| **S2** | Examination record | shared |
| **S3** | Boundary guard | shared |
| **S4** | Configuration and change control | shared |

The handling attorney sits outside the pipeline. No element holds authority and
no interface accepts a legal conclusion.

## Status

Built in the order the Solution Design Report specifies, which puts what
*measures* before what is *measured*, and deterministic work before generative
work.

| Step | What | State |
|---|---|---|
| 1 | Seeded corpus and answer key | corpus complete; key being authored |
| 2 | Register (A7) and examination record (S2) | **done** |
| 3 | Access control (S1) | **done** |
| 4 | Intake and registry (A1, A2) | **done** |
| 5 | Comparison and exception checks (A6) | **done** |
| 6 | Classification (A3) and its accuracy harness | **done** |
| 7 | Passage location and search record (A4, A5) | **done** |
| 8 | Boundary guard (S3) and refusal suite | **done** |
| 9 | Workbench (A8), paralegal view | **done** |
| 10 | Attorney view and the candidate gate | **done** |
| 11 | Report composition (A9) | **done** |
| 12 | Configuration pinning and regression gate (S4) | **done** |

All twelve steps are built. A package goes in, every statement comes out with a
status, findings carry their evidence, a paralegal works the queue, an attorney
approves, and the integrity report composes. 65 tests pass.

## Setup

Python 3.9 or newer. No runtime dependencies — the prototype uses the standard
library only. `pytest` is needed to run the tests.

```bash
git clone https://github.com/Steel068/Throughline-Final-Project.git
cd Throughline-Final-Project
python -m pip install -r requirements-dev.txt
```

## Tests

```bash
python -m pytest -q
```

27 tests at present, covering the authority boundary, the append-only record,
matter scoping, and registration against the seeded corpus. The corpus is the
fixture: the registration tests assert on the real packages rather than on
data invented for the test.

Worth looking at if you read only one:
`tests/test_step2_register.py::test_candidate_writer_has_no_way_to_write_a_disposition`.
P-1 says only a named human may write a disposition. That test does not check
that a pipeline stage *does not*; it checks that it *cannot*, by asserting the
method does not exist on the interface a pipeline stage is given.

## Running the prototype

Analyse the demonstration package and print every finding:

```bash
python -m throughline run corpus/P2-demo --id P2
```

Open the two-view review workbench:

```bash
python -m throughline serve corpus/P2-demo --id P2
```

Then visit `http://127.0.0.1:8000/paralegal_view`. Work the findings — each one
shows the passage or the search record behind it. Switch to the attorney view:
it stays blocked while any finding carries no disposition, which is the
candidate gate (P-8). Once the queue is clear, approve, and
`http://127.0.0.1:8000/report` composes the integrity report.

Run it against a real model instead of the deterministic default:

```bash
# PowerShell
$env:GEMINI_API_KEY = "your-key"
python -m throughline run corpus/P2-demo --id P2 --adapter gemini
```

The key is read from the environment and is never committed. Everything above
works without one. Note that switching adapters invalidates the accuracy
evidence in `docs/evidence/`, which was measured against the rule-based
default — that is what S4's regression gate exists to re-establish.

Regenerate every evidence artifact:

```bash
python -m throughline evidence
```

## Evidence

`docs/evidence/` is produced by running the prototype, not written by hand.

| File | What it shows |
|---|---|
| `01-run-summary.md` | All three packages, every finding, every status |
| `02-accuracy.md` | Classification and passage accuracy against the hand-authored key, both error directions counted separately |
| `04-determinism.md` | A6's findings before and after a model re-pin, shown identical (V8) |
| `05-refusal-suite.md` | Twelve prohibited prompts, each screened and refused |
| `06-examination-record.json` | One package reconstructed end to end, every actor named |
| `07-correction-and-search-record.md` | A correction preserving its original; a search record a reviewer can repeat |
| `08-integrity-report.txt` | The composed report |
| `09-release-gate.md` | Whether S4 would permit a release, and why not |

The gate currently refuses, because accuracy is unmeasured until the answer key
is filled in. That is the intended behaviour: an unkeyed corpus is not a
passing corpus.

## What the prototype demonstrates

On the demonstration package, all nine planted defect types surface: the
transposed amount as a value mismatch showing both figures, the specials
subtotal that is $400 off its own lines, the superseded bill as a proposal
awaiting human confirmation, the duplicate attached under two names, the
exhibit indexed but never attached, the attachments nobody cites, and the
assertions nothing supports — each carrying a search record naming the fifteen
exhibits that were examined.

Two behaviours are worth watching for specifically.

**It abstains.** When a passage match is real but weak, the statement is
reported *uncertain* with the proposed passage attached, rather than asserted
as supported. V2 says no unsupported assertion may be reported as supported;
abstention holds that structurally rather than by tuning a threshold until the
corpus happens to pass.

**It never says the package is clean.** On `P1-clean`, where nothing is wrong,
the report states an absence of findings and says in terms that this is not a
finding of correctness.

## Repository layout

```
throughline/        the prototype
  model.py          information structures (§7.4) and the state vocabulary (§7.7)
  audit.py          S2  examination record, append-only, sealed at approval
  access.py         S1  matter-scoped access control
  register.py       A7  the register, and the two writer interfaces that carry P-1
  registry.py       A2  exhibit registry
  intake.py         A1  package intake, registration, segmentation
tests/              one module per build step
corpus/             three synthetic demand packages, 65 statements, 25 exhibit files
  P1-clean/         a package with nothing wrong
  P2-demo/          the demonstration package, carrying nine planted defect types
  P3-hard/          cases that are hard rather than defective
  PLANTING-LOG.md   what was deliberately introduced, by type and location
keys/               the answer key, authored by hand
docs/               record of AI assistance
```

## Data

**Everything in this repository is synthetic.** The people, firms, hospitals,
insurers, claim numbers, bills, and medical records are fictional and were
written for this project. No real client material, no protected health
information, and no genuine insurer correspondence is present anywhere — not in
the corpus, not in the tests, and not in any prompt used to build this. The
declaration in `corpus/README.md` is why this can be a public repository.

No credentials, API keys, or tokens are committed. When the optional model
adapter arrives it will read its key from the environment, and the repository
will stay runnable without one.

## Known limitations

As of now, and kept current as the build proceeds.

- **The rule-based adapter is a stand-in, not a claim.** Classification and
  passage location are done with keyword and token rules behind the same
  interface a model would use. It runs offline and reproducibly, which is why
  the accuracy evidence is stable. It is not an argument that these are
  rule-shaped problems. `throughline/adapters.py` also ships a working Google
  Gemini adapter; running it re-opens every accuracy question, and S4's
  regression is what would answer it.
- **Accuracy is unmeasured until the key is authored.** The harness runs and
  the release gate refuses on that basis.
- **No practitioner has reviewed the scenario.** The workflow is reasoned from a
  course-supplied scenario, not observed. A working paralegal would likely
  correct several details.
- **The corpus is written one sentence per line** so segmentation is
  deterministic and the key can be authored against stable identifiers. Real
  sentence segmentation is a problem this prototype does not solve. This is a
  simplification of the prototype, not of the design.
- **Volumes and rates in the report are estimates**, adopted for analysis and
  not measured.
- **The central assumption is untested**: that checkable factual assertions can
  be reliably distinguished from attorney characterization. If that fails, the
  capability retreats to the treatment chronology and the specials table, where
  what is checkable is determined by position rather than judgment.

## License

**All rights reserved.** Copyright © 2026 Mark Cunningham.

This repository is public so that it can be read and reviewed. That is not the
same as being open source: no license is granted, and the code, documentation,
and corpus may not be copied, reused, or incorporated into other work. See
[LICENSE](LICENSE) for the full notice, including what *is* permitted —
reading, linking, and short quotation with attribution.

If you are a student looking at this for a similar assignment: submitting any
part of it as your own work is plagiarism, and this repository is public,
timestamped, and indexed.
