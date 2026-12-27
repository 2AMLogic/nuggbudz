# anvil:memo — Architecture & Back-Check Reference

Detailed architecture notes for `memo/SKILL.md`: strongman/red-team/comprehension layers, source-of-truth materials, project-root discovery, rubric overlays, `.latest` resolution, and the `NO-GO` terminal state. The primary skill contract lives in [SKILL.md](../SKILL.md).

## Source-of-truth, strongman, red-team & comprehension details

### Strongman scoping & independence (`memo-redteam`)
- `strongman-for.md` (dim 2 thesis calibration) and `strongman-against.md` (dim 3 back-check: `ADDRESSED` / `PARTIALLY_ADDRESSED` / `NOT_ADDRESSED`) live per-thesis in `refs/<topic>/` or `<portfolio>/research/<topic>-analysis/`, never as critic siblings.
- `memo-redteam` (#560) generates objections independently without reading `strongman-against.md` first, rendering `DEFEATED` / `SURVIVES` / `UNENGAGED`, then always writes `<thread>.{N}.redteam/calibration.md` (#913: `strongman-crosscheck` when present, `self-derived` otherwise). `redteam_survives` / `redteam_unengaged` on load-bearing objections block advance and can escalate to `no_go` at `iteration >= max_iterations - 1`.

### Cold-reader comprehension (`memo-comprehension`, #753)
- Dispatched as a fresh agent reading ONLY `<thread>.md` + `exhibits/` (no BRIEF, no `refs/`, no `skeleton.md`, no prior reviews). Answers 7 fixed questions in `answers.md`, diffs against intent in `verdicts.md` (`CLEAR` / `GARBLED` / `MISSING` / `HONEST-GAP`, where `HONEST-GAP` is a non-defect), and writes `GARBLED`/`MISSING` (`major`) + jargon list into `comments.md`. Findings-only (`_review.json` all-`null` scores, empty `critical_flags`).

### Portfolio-level shared `research/` & PDF extraction
- `resolve_refs_dirs(thread_dir)` returns `[<thread>/refs/, <portfolio>/research/]` when `<portfolio>/research/` exists (#280); per-thread basename wins on collision (`[refs/<file>]` vs `[research/<file>]`).
- `anvil/skills/memo/lib/refs_pdf.py::check_pdftotext_available()` (#167): when `True`, `extract_pdf_text` feeds `.pdf` text alongside `.md`/`.txt`/`.json`; when `False`, PDFs degrade to presence-only signals and `memo-review` logs `_summary.md.lint.refs_pdf_extraction`. Images stay presence-only.

### Per-revision directives (`REVISION_DIRECTIVE.md` / `_directives/v<N>.md`)
- Opt-in advisory prose read by `memo-revise` step 6 (newer instruction wins on conflict; paraphrased in `changelog.md` header blockquote). Cannot bypass critical flags, `--scope`, or `≥35/44`; never read by `memo-review`.

### Back-check triangle
1. **Source-of-truth leg**: memo A claim ↔ memo A `refs/` (`rubric.md` §"Refs back-check (dim 3)").
2. **Intra-memo leg**: summary ↔ detail (`MATCH` / `ABSENT` / `CONTRADICTED` / `DIVERGENT`; Phase B target `anvil/skills/memo/lib/summary_detail.py`, fixture `tests/fixtures/summary_detail_consistency/northwind_gen_attribution/`) + **skeleton↔section derivation leg** (#752, fixture `tests/fixtures/skeleton_derivation/sentinel_word_soup/`).
3. **Cross-thread leg**: memo A claim ↔ memo B §N (`ANCHOR-FOUND` / `ANCHOR-MISSING-BUT-THREAD-PRESENT` / `ANCHOR-CONTRADICTED` / `THREAD-NOT-FOUND`; Phase B target `anvil/skills/memo/lib/cross_thread_cite.py`, fixture `tests/fixtures/cross_thread_cite_consistency/northwind_meridian_stale_anchor/`).

## Project root, `BRIEF.md` schema & rubric overlays

- **Single layout (#295)**: `<project>/<slug>/<slug>.{N}/<slug>.md` (`anvil/skills/memo/lib/project_discovery.py`).
- **`quarantine:` (#914)**: optional list of literal figure/range tokens forbidden from porting to customer-facing siblings (`anvil/lib/parity.py`); literal matching only (derived arithmetic forms need manual verification).
- **`audience:` (#546)**: accepts flat list or `{primary, secondary, ...}` mapping (flattened in `primary → secondary → tertiary → <unknown>` order).
- **Registered `artifact_type` values** (`anvil/lib/project_brief/types.py::REGISTERED_ARTIFACT_TYPES`):
  - Memo subtypes (`MEMO_ARTIFACT_TYPES`): `investment-memo` (identity overlay), `position-paper`, `tactical-plan`, `vision-document`, `descriptive-thesis`, `challenge-memo`, `strategy-memo` (#394).
  - Skill-identity types (`SKILL_IDENTITY_ARTIFACT_TYPES`): `deck`, `slides`, `proposal`, `paper` — `select_overlay_for_thread` raises `OverlayLoadError` rather than scoring non-memo threads as memos (#386).
  - Consumer-declared overlays: `<consumer>/.anvil/skills/memo/rubric_overlays/<type>.json` wins over shipped overlays (#394).
- **Strict parser**: `load_project_brief` / `load_project_brief_strict` (`validate_dirs=True` warns on listed-but-missing slugs, raises on on-disk-but-unlisted slugs).

## `.latest` convenience symlinks & `resolve_latest` (#288, #473)

- `anvil/skills/memo/lib/latest_phase.py <thread-dir>` delegates to `anvil.lib.latest_resolution.update_latest_symlinks()` (single sanctioned write path; command bodies never hand-roll `ln -sfn`).
- `resolve_latest(thread_dir, slug)` precedence (non-throwing, degrades to `None`): (1) symlink wins (preserves operator pins), (2) real `.latest/` dir, (3) walk-to-highest `<slug>.<N>/`, (4) `None`.

## `NO-GO` terminal state details (step 7, issue #559)

- **Trigger conditions** (`_classify_no_go_eligibility` at `iteration >= max_iterations - 1`): load-bearing `redteam_survives`, `Strongman: NOT_ADDRESSED (load-bearing)`, or load-bearing `Summary-detail consistency: CONTRADICTED`.
- **`verdict.md` shape**: `# NO-GO — terminal`, `**Verdict**: NO-GO`, `**Iteration**`, `**Triggering flag**`, `**Source critic**`, `## Kill rationale`, `## Evidence`, `## Operator override` (`memo-revise <thread> --override-no-go "<reason>"`). Parsed by `parse_memo_verdict_no_go` / `parse_memo_verdict_kill_rationale`; `_progress.json` records `termination_reason: "NO_GO"` + `metadata.kill_rationale`.
- **Three operator paths**: (1) resurrect via `--override-no-go "<reason>"` (`metadata.no_go_overridden = true`, per-version), (2) add new `refs/` evidence + `--override-no-go`, or (3) accept kill as durable record.
