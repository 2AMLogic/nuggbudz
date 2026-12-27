# Memo Rubric — Back-Check Reference Details

Extended rationale, verdict ladders, calibration modes, Phase A/B split history, and canary anchors for the back-check sub-rules summarized in [rubric.md](../rubric.md).

## Refs back-check (dim 3) & cross-thread references

- **Partition rule**: `<thread>/refs/` (and sibling `<portfolio>/research/` resolved via `anvil/skills/memo/lib/refs_resolver.py::resolve_refs_dirs(thread_dir)`, per-thread winning on basename collisions) holds source-of-truth documents (`cv.pdf`, `transcript-foo.md`, `filing-s1.pdf`) vs. citation stubs (`# TODO: source for <claim>`).
- **Portfolio-level surfacing (#280)**: when matched in `<portfolio>/research/`, record `-> research/<file>` in `comments.md` rather than `-> refs/<file>`.
- **Cross-thread reference validation (#287 / #288)**: `[[../<other-slug>/<other-slug>.latest]]` or `[[../<other-slug>/<other-slug>.N]]` (validated via `anvil/skills/memo/lib/cross_thread_refs.py::resolve_cross_thread_refs`) uses canonical `[<other-slug>/<file>]` citation tokens and resolves `.latest` via `anvil/skills/memo/lib/latest_resolution.py::resolve_latest` (pinned symlink > real `.latest/` > highest version > `None`; Anvil never auto-creates `.latest` symlinks).
- **PDFs/images**: treated as presence-only in v0; back-check against sibling `.md` or `BRIEF.md` content unless `pdftotext` extraction ran.

## Strongman back-check (dim 3)

- Author-supplied `strongman-for.md` (calibrates dim 2 *Thesis coherence*) and `strongman-against.md` (scored under dim 3 *Evidence quality*).
- Reviewer enumerates the author-named objections in `strongman-against.md` rather than inventing new ones, tagging each `ADDRESSED` (0), `PARTIALLY_ADDRESSED` (-1 dim 3, `important`), or `NOT_ADDRESSED` (-2 dim 3 + critical-flag candidate if load-bearing; -1 `important` if non-load-bearing).
- Phase A is pure reviewer-prose judgment (`commands/memo-review.md` step 4g; `commands/memo-draft.md` step 3).

## Red-team back-check (dim 2 + dim 3, issue #560 & #913)

When a `<thread>.{N}.redteam/` sibling exists (`commands/memo-redteam.md`), it layers additively over the author-supplied strongman:

- **Bar**: `DEFEATED` requires the memo's rebuttal to *win* on merits (not merely engage). `SURVIVES` (load-bearing) emits critical flag `redteam_survives` (-2 dim 3, `critical`); `UNENGAGED` (load-bearing) emits `redteam_unengaged` (-2 dim 3, `critical`). Non-load-bearing instances score `important` (-1 dim 3, no critical flag).
- **Dim ownership**: red-team owns dims 2 and 3 (`score: null` on dims 1, 4–9); `anvil/lib/critics.py::aggregate` merges dims 2–3 via mean-of-non-null and unions all critical flags (`advance: false` if non-empty; dedicated NO-GO terminal state belongs to #559).
- **Calibration crosscheck (`calibration.md`, always emitted)**:
  - `strongman-crosscheck` mode (when `strongman-against.md` exists): classifies objections into Anticipated, Novel (blind-spot signal), and Over-weighted.
  - `self-derived` mode (when no `strongman-against.md` exists): uses the memo's risk register, concessions, and kill-criteria as the anticipated set (must note at top of `calibration.md` that self-derived sets are generous to the author; `_meta.json` records `calibration_mode`). Audit-trail only; emits no findings or critical flags.

## Comprehension back-check (findings-only, issue #753)

- `memo-comprehension` (`commands/memo-comprehension.md`) runs a blind read (memo body + `exhibits/` only — no BRIEF, research, rubric, or prior review) against a 7-question questionnaire to catch "word-soup" drafts that score well on atom-level dimensions while failing to transmit core thesis/ask.
- **No dimension, no score, no critical flags** (`_review.json` carries all-`null` scores and empty `critical_flags`). Findings land at `major` in `<thread>.{N}.comprehension/comments.md`.
- **Verdicts on core 5 questions**: `CLEAR` (no finding), `GARBLED` (`major`), `MISSING` (`major`), `HONEST-GAP` (genuinely unresolved AND plainly acknowledged in body — no defect, no finding). Undefined load-bearing terms become a `major` jargon list; missing context feeds advisory `scope: expand` candidates.

## Figure + hyperlink enrichment (dim 3, advisory `scope: expand`, Epic #328 / #333)

Formalizes the `.enrich/` canary inside canonical `comments.md` without modifying the dim 3 /6 score (Wait-list / Track B deterministic detectors `hyperlink-resolver` and `citation-coverage` remain deferred Phase B `tool_evidence` siblings).

| Class | Severity | `comments.md` shape | Dim 3 impact |
|---|---|---|---|
| 1. Missing figure (load-bearing claim) | `major` (`scope: expand`) | Names claim, proposes chart/diagram shape, points to `anvil/lib/figures/palette.py` or `mermaid-theme.json` | None |
| 1. Off-brand figure | `minor` (`scope: expand`) | Names figure path, describes divergence from `ANVIL_NAVY`/`ANVIL_INK`/`ANVIL_MUTED`, proposes regeneration via `anvil.mplstyle` | None |
| 2. Missing / placeholder alt (`![](p)`, `"image"`, `"Figure 2"`) | `major` (`scope: expand`) | Names image source line, proposes descriptive alt | None |
| 2. Inadequate-length alt (<~10 chars) | `minor` (`scope: expand`) | Names image, proposes descriptive alt | None |
| 3. Broken prose-to-figure reference ("see Figure N" missing) | `major` (`scope: expand`) | Names broken ref, proposes generating figure or removing ref | None |
| 4. Suggested-but-missing hyperlink | `nit` (`scope: expand`) | Names claim and arXiv/Crossref/vendor link shape | None |

- Participates in the expand trim-candidate rule (`major` `scope: expand` additions ≥1 paragraph/subsection require naming what to trim or confirming budget room).
- Can be scoped out per thread via `rubric_overrides.dim_3_calibration` (e.g., prose-only synthesis briefs). Respects declined enrichments from prior revisions.

## Summary-detail consistency & skeleton derivation (issue #245, #752)

- **Why separate from Thesis/Evidence dims**: per-section dims cannot detect when summary callouts/abstracts contradict body detail (worked canary fixture: `tests/fixtures/summary_detail_consistency/northwind_gen_attribution/`).
- **Load-bearing summary claims**: page-1 callouts (`> [!IMPORTANT]`/`[!NOTE]`), `## Abstract`/`## TL;DR`/`## Executive summary`, opening thesis paragraphs, `## What we believe`/`## Key claims`, explicit `§N` forward refs — specifically bolded, numbered, italicized, or obviously load-bearing claims.
- **Verdicts (`summary_detail_consistency`)**: `MATCH` (silent), `ABSENT` (`important`; `critical` if thesis/recommendation basis), `CONTRADICTED` (**always `critical`** → critical-flag candidate `"Summary-detail consistency: CONTRADICTED"` as `verdict.md` priority #1), `DIVERGENT` (`suggestion`; `important` if recommendation shifts). Severity vocabulary (`critical`/`important`/`suggestion`) intentionally differs from mechanical `lint.*` (`error`/`warning`/`info`).
- **Skeleton↔section derivation leg (#752)**: checks `<thread>.{N}/skeleton.md` root + per-section claims against body sections (`MATCH`, `ABSENT`, `CONTRADICTED`, `DIVERGENT`; critical flag if `CONTRADICTED` or root `ABSENT`). Undefined coinage load-bearing in body prose but absent from `skeleton.md` emits `DIVERGENT` (`important`). If `skeleton.md` is absent, emits `ran: false` with zero findings or deductions. Fixture: `tests/fixtures/skeleton_derivation/sentinel_word_soup/`.
- Phase B optional detectors: `anvil/skills/memo/lib/summary_detail.py` and `anvil/skills/memo/lib/skeleton_derivation.py`.

## Cross-thread citation back-check (dim 3, issue #236)

Closes leg 3 of the back-check triangle (memo A claim ↔ memo B §N; canary fixture: `tests/fixtures/cross_thread_cite_consistency/northwind_meridian_stale_anchor/`).

- **Four citation shapes detected permissively**: `<slug>/<slug>.<N>/<slug>.md`, `<slug> §X`, `output/<slug>/...`, and backticked `` `<slug>/<slug>.<N>/<slug>.md` §<X> ``.
- **Resolution**: defaults to highest-`N` version of `<slug>` unless pinned to a specific `.N` (pinned version gets a positive note in dim 3 justification).
- **Verdicts & Dim 3 penalties**:
  - `ANCHOR-FOUND` — silent, 0 deduction.
  - `ANCHOR-MISSING-BUT-THREAD-PRESENT` — `important`, **-1 dim 3**.
  - `THREAD-NOT-FOUND` — `important`, **-1 dim 3**.
  - `ANCHOR-CONTRADICTED` — `critical`, **-2 dim 3 + critical-flag candidate** (`Cross-thread cite: ANCHOR-CONTRADICTED`; revision priority #1 in `verdict.md`).
  - `suggestion` — 0 deduction (minor spelling variants).
- Phase A runs as reviewer prose (`commands/memo-review.md` step 4f); optional Phase B detector: `anvil/skills/memo/lib/cross_thread_cite.py`.
