---
name: project-book
description: Assemble a multi-thread project into one compiled book — stage the latest version of every chapter thread into a consumer-owned master LaTeX document, compile it (two-pass XeLaTeX), and report per-thread convergence state.
domain: anvil
type: skill
user-invocable: true
---

# anvil:project-book — Assemble a multi-thread project into one book

The `project-book` skill is a recurring **build** tool: given a project root
(the directory carrying `BRIEF.md`), it stages the `.latest`-resolved version
of every chapter thread into a consumer-owned master document and compiles one
deliverable — `book.pdf`:

```
<project>/
  BRIEF.md                 # documents: list + build: block
  00-introduction/         # chapter thread (any artifact skill)
    00-introduction.5/
      chapter.tex          # per-thread chapter source
  01-childhood/ ...
  book/
    book.tex               # consumer-owned master document (memoir/…)
    preamble.tex           # consumer-owned shared preamble
    chapters/              # ← staged here (gitignored build dir)
      .anvil-book-build    #   marker authorizing the blow-away rebuild
      00-introduction.tex  #   copied from the latest version dir
      01-childhood.tex
      appendix.tex         #   placeholder (thread not started)
    book.pdf               # ← compiled output
  BOOK_REPORT.md           # ← per-thread build report (gitignored)
```

The **consumer owns the master document** (`book.tex` + `preamble.tex`,
typically the LaTeX `memoir` class). This skill never owns the template — it
orchestrates *staging + compile + reporting* around the consumer's document.
Like `project-share` and `project-scout`, it is project-scoped and
artifact-agnostic: any thread from any artifact skill (memo, essay, report, …)
can be a chapter, so it lives as a standalone skill rather than on any single
artifact skill's command surface. Its output is a genuine deliverable
(`book.pdf`) — "skill identity = artifact identity" (CLAUDE.md).

## Build does not block on quality

Quality gates live at per-thread convergence (each thread's own `review` +
`audit`). The assembly step must **always** be able to produce a preview PDF:

- **EMPTY threads** (no version dir) and threads whose resolved version dir
  lacks the chapter file get a generated **placeholder chapter** — the master
  document always compiles, even during early project phases.
- Threads **not at READY/AUDITED**, a review score **below the advance
  threshold**, a review that **carries a critical flag**, or an
  audit that is **flagged or cannot be read** generate a **warning** in
  `BOOK_REPORT.md` — never a compile block.
- A staged version **no critic has read yet** (revised since its last
  review/audit, or pinned behind the version that was reviewed) is staged
  like any other and reported on its own state — it never inherits another
  version's score or audit (see "Critic evidence is tied to the staged
  version" below).

The only hard failures are structural: a marker-guard refusal, a path
collision, an `order` slug missing from `documents:`, or xelatex absent.

## What this skill does

- **Resolves** each thread's current version via the canonical resolver
  (`anvil/lib/latest_resolution.py::resolve_latest`): pinned `.latest` symlink
  > real `.latest` dir > walk-to-highest.
- **Derives** each thread's lifecycle state from the staged version's own
  critic siblings (see "How a chapter's state is derived" below), reads the
  review score from that version's own `.review` sibling (numerator via
  `anvil/lib/critics.py`, denominator + threshold from the sibling's
  `_meta.json` version stamp), and notes the audit state.
- **Stages** one `<slug>.tex` per chapter into `chapters_dir` (in declared
  `order`), copying the slug-resolved `chapter_filename` (the `{slug}` token
  is substituted per thread) or generating a placeholder. The chapters dir
  is a **marker-guarded blow-away rebuild** —
  stale chapters from threads removed from `order` disappear by construction.
- **Compiles** the consumer `master_doc` with **two-pass XeLaTeX** via
  `anvil/lib/render_gate/compile_and_gate.py::compile_and_gate` (the skill does not roll its
  own LaTeX invocation) and writes `out_pdf`.
- **Reports** `BOOK_REPORT.md`: a per-thread table (slug, resolved version,
  state, score/44, audit state, recommended next command) plus a "Build
  warnings" section.

### Critic evidence is tied to the staged version (#1629)

A critic sibling records the result for exactly one version — the one whose
directory name it extends (`<slug>.3.audit/` audits `<slug>.3/`;
`anvil/lib/snippets/version_layout.md`). The report therefore judges the
staged chapter **only on its own siblings**: `<staged version>.review/` and
`<staged version>.audit/` are the sole inputs to its Score and Audit cells,
its state, its quality warnings and its next command.

The thread's most recent review and audit stay visible when they describe a
*different* version, in parentheses and tagged with that version:

```
| Thread | Version | State | Score | Audit | Next command |
|--------|---------|-------|-------|-------|--------------|
| `01-childhood` | .2 | REVISED | — (.1: 42/44) | — (.1: clean) | /anvil:memoir-review |
```

Read that row as: `.2` is staged, nothing has reviewed or audited `.2`, and
the 42/44 + clean audit belong to `.1`. Two layouts produce it — a chapter
**revised after its audit** (the new version has no siblings yet), and a
`.latest` **pin** at a version other than the one last reviewed (the
parenthesised version is then *newer* than the staged one). A legend line
under the table repeats the rule whenever a parenthesised result appears.

Both current and historical evidence come from real critic directories.
The collector skips critic-directory symlinks and follows chapter version pins.
For a real `<slug>.latest/` directory, the matching siblings are real
`<slug>.latest.review/` and `<slug>.latest.audit/` directories.

### How a chapter's state is derived (#1680)

A chapter's state is read from the staged version's own critic siblings;
only a version no critic has reviewed falls back to its `_progress.json`.
The draft and revise commands record
only `draft`, `revise` and `figures` in the version directory; review and
audit record their phase in their own sibling's `_progress.json`
(`anvil/lib/snippets/progress.md`). Reading a review phase from the version
directory never showed one, so a chapter that was reviewed and audited came
out DRAFTED — or REVISED, once revised — with a "has not converged" warning
and a recommendation to run a review that already existed.

| The staged version's own siblings | State | Next command |
|---|---|---|
| No `.review` | From the version directory's `_progress.json`: DRAFTED, or REVISED once a revise command wrote it | review |
| `.review` does not advance | REVIEWED | revise |
| `.review` advances, but `.audit` is missing, flagged or unreadable — or a `.corpus-audit` sibling is not clean | READY | audit |
| `.review` advances, `.audit` is clean, and `.corpus-audit` (when present) is clean | AUDITED | — |

A review **advances** when its score is at or above the `advance_threshold`
stamped in its `_meta.json`, it carries no critical flag — a
`pending_dependency` marker included, since an unresolved marker withholds
READY/AUDITED (`anvil/lib/convergence.py`) — and it marks no rubric
dimension critical. A review whose score or threshold cannot be read does
not advance.

The Audit column shows the `.audit` sibling alone. The build warnings name
what holds a chapter back: a review carrying a critical flag, and
an audit or corpus audit that is flagged or cannot be read.

## Configuration (BRIEF.md `build:` block — all optional)

```yaml
build:
  order:                        # authoritative include-list AND ordering
    - 00-introduction
    - 01-childhood
    - appendix
  master_doc: book/book.tex     # consumer-owned master document (required for compile)
  chapters_dir: book/chapters   # where to stage per-thread chapter files
  chapter_filename: chapter.tex # per-thread filename template to look for
  out_pdf: book/book.pdf        # output PDF path (default: <chapters_dir>/../book.pdf)
```

Zero-config works: with no `build:` block, every `documents:` entry is a
chapter in BRIEF order with the framework defaults (`book/chapters`,
`chapter.tex`). The parser is skill-local (`lib/config.py::BookConfig`) — the
shared `ProjectBrief` model is not extended; the BRIEF parser already ignores
unknown top-level frontmatter keys, so the `build:` block is safe in any BRIEF
today (the same precedent `project-share`'s `export:` block relies on).

### `chapter_filename` is a per-thread template (#864)

`chapter_filename` names the file to look for **inside each thread's resolved
version dir**. It is a bare filename (no path separators) in which the literal
token `{slug}` is substituted with that thread's own slug:

```yaml
build:
  chapter_filename: '{slug}.tex'   # 00-introduction/00-introduction.3/00-introduction.tex
```

A value with no `{slug}` token — the `chapter.tex` default — resolves to
itself for every thread, so every pre-existing config behaves exactly as
before.

**Zero-config default by artifact type.** When the `build:` block does *not*
set `chapter_filename` at all, the effective template is chosen per document:

| `documents:` entry `artifact_type` | Default template |
|---|---|
| `memoir` | `{slug}.tex` (memoir's slug-echo body contract — "never `chapter.tex`", #295) |
| anything else / absent | `chapter.tex` |

An explicit `build.chapter_filename` always wins — for memoir threads too —
so a project that already pinned a filename is never silently overridden. (The
"was it set?" test is pydantic's `model_fields_set`, so spelling out
`chapter_filename: chapter.tex` is honored verbatim rather than being
re-read as "unset.")

`order` semantics: when present it is the authoritative include-list and
ordering — slugs omitted from `order` are excluded (noted in the report);
slugs in `order` that don't appear in `documents:` are a hard error naming the
slug. Absent `master_doc` → **staging-only mode** (chapters staged, no
compile, report still produced).

## Commands

| Command                                        | What it does                                                                            |
|------------------------------------------------|------------------------------------------------------------------------------------------|
| `/anvil:project-book <project-dir>`            | Stage chapters + two-pass compile `master_doc` → `out_pdf` + write `BOOK_REPORT.md`.    |
| `/anvil:project-book <project-dir> --dry-run`  | Print the full per-thread plan (resolved versions, staged filenames, state). No writes. |

See `commands/project-book.md` for the operator-facing contract.

## Safety: the marker guard

The chapters dir is deleted and rebuilt on each run — but **only** when it
doesn't exist, is empty, or contains the `.anvil-book-build` marker from a
previous run. A non-empty chapters dir without the marker is a **hard
refusal** with no deletion. Defense-in-depth: at plan time, a `chapters_dir`
that contains a thread directory, or an `out_pdf` / `master_doc` nested inside
the chapters dir, is rejected before the rebuild ever runs.

## XeLaTeX preflight

`check_xelatex_available()` runs before the compile. When xelatex is absent
the command **stages the chapters** (so the consumer can compile manually) and
emits a hard error with the `XELATEX_REMEDIATION` install story — the staging
dir is preserved; it does not silently skip.

## Gitignore

`chapters_dir` and `out_pdf` and `BOOK_REPORT.md` are build artifacts. When
the chapters dir is not covered by the consumer's `.gitignore`, the run prints
a one-line suggestion. It does **not** auto-edit the consumer's files.

## State machine

The skill does not produce a versioned artifact. It runs to completion as a
single invocation; the on-disk evidence is the staged `chapters/` tree, the
compiled `book.pdf`, and the `BOOK_REPORT.md` provenance report.

## Lib primitives composed

- `anvil/lib/project_brief/` — `load_project_brief_strict` for the
  `documents:` list and default ordering.
- `anvil/lib/latest_resolution.py` — `resolve_latest(thread_dir, slug)` per
  thread.
- `anvil/lib/render.py` — `check_xelatex_available()` + `XELATEX_REMEDIATION`.
- `anvil/lib/render_gate/` — `compile_and_gate` (two-pass LaTeX + gate).
- `anvil/lib/critics.py` — `load_review` + `aggregate` for review scores.
- Skill-local `lib/`: `config.py` (BookConfig + `build:` parser), `collect.py`
  (per-thread resolution + state + score + audit), `stage.py` (marker-guarded
  rebuild + placeholder generation), `compile.py` (xelatex preflight + two-pass
  `compile_and_gate` wrapper), `report.py` (`BOOK_REPORT.md`), `orchestrate.py`
  (single `run()` entry).

## Out of scope (explicit follow-ons)

- Multi-format output (only LaTeX/PDF; Pandoc/Markdown assembly is future).
- Consumer-owned template management within the skill (template lives in the
  consumer project).
- Continuous watch mode; partial builds (always builds all threads in `order`).
- Per-chapter critic integration (per-thread critics remain per-skill).
- `build:` block absorption into the shared `ProjectBrief` model (lib promotion
  trigger: a second consumer).

## Tests

Fixtures are programmatic builders in `tests/_book_fixtures.py`. Test files
(distinct filenames per the #58 packaging convention; lib loaded under the
unique package name `project_book_lib` via `tests/_project_book_skill_lib.py`
per the #367 / #372 precedent):

- `test_project_book_config.py` — `build:` parsing + defaults + malformed shapes.
- `test_project_book_collect.py` — `.latest` precedence, state derivation,
  score/audit reading, EMPTY detection, and the #1629 rule that only the
  staged version's own siblings feed its state (revised-after-audit, pinned
  behind an audit, real `.latest` dir).
- `test_project_book_stage.py` — chapter copy, placeholder generation, marker
  guard, gitignore suggestion.
- `test_project_book_compile.py` — xelatex-missing hard error, master-only
  placeholder scan (#1613), two-pass compile, PDF relocation, gate failure
  passthrough.
- `test_project_book_report.py` — table rows, warnings section, excluded slugs,
  report written at project root, other-version results rendered in
  parentheses with their version + legend (#1629).
- `test_project_book_dry_run.py` — SHA-256 snapshot: dry-run leaves the tree
  byte-identical.
- `test_project_book_idempotent.py` — re-run same layout; stale chapter removal;
  build-does-not-block; end-to-end smoke compile.
- `test_project_book_guard.py` — foreign-dir refusal, collision rejection,
  xelatex-missing staging preservation.
