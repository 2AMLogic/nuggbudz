---
name: memo-review
description: Reviewer command for the memo skill. Scores the latest memo version against the 9-dimension /44 rubric and writes a read-only review sibling directory.
---

# memo-review — Reviewer

**Role**: reviewer.
**Reads**: latest `<thread>.{N}/` (`<thread>.md`, `exhibits/`, `skeleton.md`, `_progress.json`).
**Writes**: `<thread>.{N}.review/` (`verdict.md`, `scoring.md`, `comments.md`, `findings.md`, `_summary.md`, `_meta.json`, `_progress.json`) — **read-only once written**.

For extended pre-flight rationales, worked `meridian-synthesis` override examples, full JSON field dictionaries, and `findings.md` 3-shape templates, see [references/review-preflights-and-backchecks.md](../references/review-preflights-and-backchecks.md) and [references/review-scoring-and-outputs.md](../references/review-scoring-and-outputs.md).

## Inputs & Outputs

- **Inputs**: `<thread>` slug, highest `<thread>.{N}/<thread>.md` (enumerating digit-`N` dirs), `anvil/skills/memo/rubric.md` (9 dims, /44, ≥35), optional `.anvil/skills/memo/rubric.overrides.md`, optional `<project>/BRIEF.md` `rubric_overrides:` (`load_rubric_overrides_for_slug`), optional `voice:` docs (`resolve_voice_docs`, `anvil/lib/snippets/voice_grounding.md`), and optional `--rescore-mode <rescore-id>` (#368).
- **Reader dispatch order**: structured `rubric_overrides:` on `<project>/BRIEF.md` `documents:` wins over freeform `"Critical reviewer guidance"` prose (prose serves as context fallback when both exist, or primary inline guidance when structured overrides are absent).
- **Outputs**: `<thread>.{N}.review/` written **atomically** via `anvil/lib/sidecar.py::staged_sidecar` (`verdict.md`, `scoring.md`, `comments.md`, `_summary.md`, `_meta.json`, `_progress.json`, plus `findings.md`) through leading-dot `.<thread>.{N}.review.tmp/` (#350, #376).

## Procedure

1. **Discover state**: find highest `N` with `<thread>.{N}/<thread>.md`. Sweep stale staging dir for THIS reviewer only via `anvil/lib/sidecar.py::cleanup_one_staging(<thread>.{N}.review)` (parallel-safe — #376). If `<thread>.{N}.review/` exists with `verdict.md`, exit early (idempotent).
2. **Resume contract**: because `staged_sidecar` uses atomic `Path.rename`, any partial pre-#350 `<thread>.{N}.review/` lacking `verdict.md` is deleted and re-reviewed.
3. **Open the staged sidecar**: invoke `anvil/lib/sidecar.py::staged_sidecar(final_dir=<thread>.{N}.review, required_files=["verdict.md", "scoring.md", "comments.md", "_summary.md", "_meta.json", "_progress.json"])` and write all outputs inside the yielded `.<thread>.{N}.review.tmp/` staging dir (`_progress.json` written last before atomic rename). Initialize `_progress.json` (`phases.review.state = in_progress`, `started = <ISO>`) and `_meta.json` (`scorecard_kind: "human-verdict"`, `rubric_id: "anvil-memo-v2"`, `rubric_total: 44`, `advance_threshold: 35`). Cache `prior_rubric_id` from `<thread>.{N-1}.review/_meta.json` if present (`None` on iteration 1 or legacy pre-#346 review).
   - **When `--rescore-mode <rescore-id>` is set (#368)**: re-route `final_dir` to `<thread>.{N}.review.rescore-<rescore-id>` (`staging_path_for` gives `.<thread>.{N}.review.rescore-<rescore-id>.tmp/`), look up prior review at `<thread>.{N}.review/_meta.json` (NOT `N-1`), stamp `rescore_state: "completed"` + `rescore_id: "<rescore-id>"` in `_meta.json` (preserving `rescore_source`), and leave `<thread>.{N}.review/` untouched. Byte-identical default behavior when unset.
   - **Non-Python-driver ordering (#645)**:
     1. **Primary — `python -m anvil.lib.sidecar` CLI shim** (consumer repos: `uv run --project .anvil python -m anvil.lib.sidecar`): `cleanup <final_dir>` → `stage <final_dir>` → write all 6 required files inside printed `.tmp/` → `commit <final_dir> --required verdict.md,scoring.md,comments.md,_summary.md,_meta.json,_progress.json`.
     2. **Last resort — manual `mv`-based staging**: `rm -rf .<final_dir>.tmp/`, `mkdir`, write all files (`_progress.json` last), verify count via `ls -1`, `mv .<final_dir>.tmp <final_dir>`, and stamp `"atomicity_fallback": "manual-mv"` in `_meta.json`.
4. **Read inputs**: load `<thread>.md`, `exhibits/`, `rubric.md`, and `_progress.json.metadata.target_length_resolved` (preventing drift vs. `BRIEF.md` edits; legacy fallback re-resolves `target_length_overrides["<N>"]` → `target_length` → unset).
4b. **Run pre-flight image-reference lint (#146)**: run `anvil/skills/memo/lib/memo_image_refs.py::lint_memo_image_refs(<thread>.{N}/)`. Honor `<!-- anvil-lint-disable: memo_image_refs_exist -->`. Cache `LintResult` and `lint_critical_flag = (lint.errors > 0)`.
4c. **Read render-gate findings (non-blocking, graceful-degrade — Phase 4 / #196)**: read `<thread>.{N}/_progress.json.render_gate` (written by `memo-render`, `memo_page_fit` severities preserved verbatim). If `_progress.json` or `render_gate` is absent (legal pre-Phase-3 / unrendered state), degrade to `{"ran": false, "reason": "no render_gate block in _progress.json"}`. Non-blocking — findings do not abort review or force `advance: false` (mirrors `deck-review` `_summary.md.lint`).
4d. **Run memo↔deck parity lint (Phase A, warning-only — #215, #553, #914)**: discover highest sibling `<thread>.{M}/deck.md` (gracefully skip with `ran: false` if none) and call `anvil/skills/memo/lib/parity_lint.py::lint_memo_deck_parity(<thread>.{N}/, deck_sibling)`. `quarantine:` tokens in project `BRIEF.md` shift matching tokens to `only_in_memo_quarantined` and flag deck occurrences as `quarantine_violation` (derived arithmetic forms are not detected mechanically). Also surfaces `only_in_memo_economic` (#553) for schema parity. Honor `<!-- anvil-lint-disable: memo_deck_parity -->`. Phase A is `warning`-only — parity findings **do NOT contribute** to `lint_critical_flag`.
4e. **Run summary-detail consistency & skeleton derivation back-checks (Phase A — #245, #752)**: scan page-1 callouts, abstracts/TL;DRs, thesis paragraphs, `What we believe`, and `§N` refs (`MATCH`, `ABSENT`, `CONTRADICTED` [always `critical`], `DIVERGENT`; emit `ran: false` if no summary blocks). In the same pass, check `<thread>.{N}/skeleton.md` against body sections (`skeleton_derivation`, `ran: false` observational skip when absent; flag undefined body jargon absent from `skeleton.md` as `DIVERGENT` / `important`). Cache `summary_detail_critical_flag` and `skeleton_derivation_critical_flag`.
4f. **Run cross-thread citation back-check (Phase A — #236)**: enumerate `<slug>/memo.<N>/<thread>.md`, `<slug> §X`, `output/<slug>/...`, and backticked cites (`ran: false` if none); resolve to highest-`N` unless version-pinned (`ANCHOR-FOUND`, `ANCHOR-MISSING-BUT-THREAD-PRESENT` [-1 Dim 3], `THREAD-NOT-FOUND` [-1 Dim 3], `ANCHOR-CONTRADICTED` [-2 Dim 3 + critical flag]). Cache `cross_thread_cite_critical_flag`.
4g. **Run strongman back-check (Phase A — #330)**: scan `resolve_refs_dirs(<thread_dir>)` (including one-level subdirectories) for `strongman-for.md` (calibrates Dim 2) and `strongman-against.md` (`ADDRESSED`, `PARTIALLY_ADDRESSED` [-1 Dim 3], `NOT_ADDRESSED` [-2 + critical flag if load-bearing, else -1]). Emit `ran: false` when absent. Cache `strongman_critical_flag`.
4h. **Load `rubric_overrides` (#233/#265/#296)**: call `anvil/skills/memo/lib/project_brief.py::load_rubric_overrides_for_slug(<project_dir>, <slug>)` (empty `RubricOverrides` on absence).
4i. **Load artifact-type rubric overlay (#286/#386/#394)**: call `anvil/skills/memo/lib/rubric_overlays.py::select_overlay_for_thread(<thread_dir>)` (covers `MEMO_ARTIFACT_TYPES` + consumer overlays), returning `RubricOverlay` (`weight_adjustments`, `calibration_prose`) or `None`. Skill-mismatch (`deck`/`slides`/`proposal`) or missing consumer overlay raises `OverlayLoadError` — halt loudly and surface error.
4j. **Resolve `recommendation_target` across thread + project `BRIEF.md` (#348/#837)**: call `anvil/skills/memo/lib/project_brief.py::load_recommendation_target_resolved(<thread_dir>, <project_dir>, <slug>)` → `(value, source)` (`"thread"` first, then `"project"`, else `"default"`). Cache as `recommendation_target_resolved` / `recommendation_target_source`.
4k. **Run numeric-consistency pre-scoring check (advisory — #462)**: `uv run --project .anvil python -m anvil.lib.numeric_consistency <thread>.{N}/ --write-review` (`<thread>.{N}.numeric/_review.json`, warning-only, never blocking; suppressible via `<!-- anvil-lint-disable: numeric_consistency -->`).
4l. **Load voice grounding docs (conditional — #461)**: call `anvil/lib/project_brief/voice.py::resolve_voice_docs(<project_dir>)` per `anvil/lib/snippets/voice_grounding.md`. If no `voice:` block exists, skip completely (byte-identical pre-#461). When active, record any missing doc as a **`major` finding in `comments.md`** while keeping tier ACTIVE.
4m. **Run version-drift check (Phase A, mechanical — #746)**: call `anvil/skills/memo/lib/version_drift.py::compute_drift(<thread>.{N}/)` over current and prior versions (`N-1`, `N-2`). Tracks 7 metrics (`word_count`, `bold_span_count`, `bold_word_share`, `hedge_marker_count`, `meta_commentary_count`, `mean_sentence_length`, `exhibit_count`); only the 3 densification metrics fire (`severity: major`, `scope: reduce`) when increasing across **both** consecutive transitions (`N-2 → N-1` and `N-1 → N`). Single-transition increases are observational only. Graceful-skip (`ran: false`) when `N=1` or prior unreadable. **Never sets `critical_flag`**. Cache `VersionDriftResult`.
4n. **Run pending-marker gate (deterministic, unconditional — #841)**: `uv run --project .anvil python -m anvil.lib.pending_marker <thread>.{N}/ --write-review`. Active `[PENDING <source>]` markers write `<thread>.{N}.pending/_review.json` with `pending_dependency` flag (**no dimension penalty**, never blocks `advance`, holds `READY` → `REVIEWED`). Manual fallback scans literal `[PENDING <source>]` and logs fallback in `comments.md`.

5. **Score each dimension** (1–9 per `rubric.md`, table `# | Dimension | Weight | Score | Justification` in `scoring.md`):
   - **Quoted-evidence requirement (#464 / #478)**: follow `anvil/lib/snippets/rubric.md` §"Dimension scoring guidance" rule 1 — embed ≥1 verbatim inline quote `"..."` from `<thread>.md` with location anchor (`("quote" — §2.1)`), or `no instance of <X> found` at full weight only. **Elision with `...` / `…` is permitted** within `ELISION_WINDOW_CHARS`.
   - **Dim 1 (`recommendation_target: undecided`, #348)**: when cached value == `"undecided"`, score decision-framework clarity and append verbatim suffix `"recommendation_target: undecided — scoring dim 1 on decision-framework clarity, not recommendation clarity"` (between overlay suffix and per-doc `dim_1_calibration` suffix). Inert otherwise.
   - **Dim 8 (Voice grounding, #461)**: when `voice_docs_resolved` is non-empty, score against resolved docs, quote a corpus exemplar per voice deduction, run *would I, the AI, also write this sentence?*, route anti-stance violations to step 6, and append verbatim suffix `"voice grounding active — dim 8 scored against <resolved values/style_guide paths>; voice deductions must quote corpus exemplars"`. Order: base reviewer-prose justification → artifact-type overlay suffix (if any, step 4i) → triggered voice-grounding suffix (this sub-step) → per-doc `dim_8_calibration` suffix. Inert when empty.
   - **Dim 9 (*Rhetorical economy*, #242/#463/#1042)**: when `< 4/4`, cite named anti-patterns AND echo each instance as `scope: reduce` in step 8. Consult advisory `memo_rhetoric_lint` hits in `render_gate.findings`, while exempting plain-language teaching passages (`anvil/lib/snippets/plain_language.md`).
   - **Dim 3 (Refs back-check, #144/#167/#280/#287)**: iterate `anvil/skills/memo/lib/refs_resolver.py::resolve_refs_dirs(<thread_dir>)` (`refs/` then `<portfolio>/research/`, partitioning source-of-truth materials vs. citation stubs per `SKILL.md` §"Source-of-truth materials"). Back-check **at least one claim** per refs-document type (`VERIFIED` 0, `UNVERIFIED` -1, `CONTRADICTED` -2 + critical-flag candidate, `NOT-IN-REFS` 0). Inactive (falls back to citation hooks) when no source-of-truth files exist. Call `refs_pdf.py::check_pdftotext_available()`: extract `*.pdf` when `True` (empty extraction → info note that PDF is image-based, presence-only, no deduction); treat PDFs as presence-only with `PDFTOTEXT_REMEDIATION` when `False`. Also validate `[[../<other-slug>/<other-slug>.latest|.N]]` cross-thread refs (`cross_thread_refs.py`, tolerates `.latest` symlinks, -1 per unresolved ref).
   - **Dim 7 (Length targets, #121/#145/#196)**: compare actual word count against declared `target_length_resolved`, recording both declared range and actual count (append `(from overrides.<N>)` when `source == "overrides.<N>"`; calibrate modest `<= ~15%` note vs. meaningful deviation deduction; plus second-layer advisory `render_gate_block.pages` when available).
   - **Rubric overrides suffix (#233/#265)**: apply `anvil/skills/memo/lib/rubric_overrides_suffix.py` (`calibration applied: <override text>`) per affected dimension.
6. **Identify critical flags**: evaluate `rubric.md` flags, open-ended deal-breakers, voice anti-stance violations, and `_classify_no_go_eligibility` NO-GO escalation (`redteam_survives` / load-bearing `Strongman: NOT_ADDRESSED` / load-bearing `Summary-detail consistency: CONTRADICTED` at `iteration >= max_iterations - 1` → emit `CriticalFlag(type="no_go", ...)`). Do NOT include `pending_dependency`.
7. **Compute total & verdict**:
   - `advance = (total >= 35) AND (no critical flags) AND (lint.errors == 0)` (`anvil/lib/critics.py::aggregate` + `convergence.blocking_critical_flags`, which excludes `pending_dependency`). Include `summary_detail_critical_flag`, `skeleton_derivation_critical_flag`, `cross_thread_cite_critical_flag`, `strongman_critical_flag`, and `redteam_survives`/`redteam_unengaged` via the critical-flag clause (never duplicate aggregator logic).
   - **Terminal-state gate for READY (#841)**: compute `ready = advance AND (no active pending_dependency)` — holds `REVIEWED` until markers resolve.
   - **NO-GO terminal verdict (#559)**: `no_go_critical_flag == true` sets `Verdict.NO_GO`, `advance: false`, `termination_reason: "NO_GO"`, `metadata.kill_rationale`.
   - Append `score_history` row `{iteration, total, threshold: 35, rubric_id: "anvil-memo-v2"}`.
7b. **Validate scorecard arithmetic (deterministic write-time hard gate — #392)**: run `anvil/lib/scorecard_check.py::check_scorecard` (composing `parse_memo_scoring_table`) or `check_review_dir(<staging dir>)` against stamped pool + overlay `weight_adjustments` (e.g. `vision-document` → effective pool `38`, `investment-memo` → `44`). Catches `weights_sum_mismatch` (e.g. `weights_sum_mismatch: 48 != 44`), `score_out_of_bounds`, `total_mismatch`, `advance_inconsistent`, `pool_unstamped`. Fix transcription slips and re-run; persistent errors force `advance: false` + critical flag `Scorecard arithmetic (lint)`. Cache `scorecard_lint_block` (`_summary.md` `"scorecard_lint"`) and compact list for `_meta.json.scorecard_lint`. Read-time consumers treat legacy malformed sidecars as advisory without mutating them.
7c. **Validate quoted evidence (deterministic write-time self-check — #464)**: run `uv run --project .anvil python -m anvil.lib.evidence_check <thread>.{N}/ --scoring <staging dir>/scoring.md` inside staging. Fix any `missing_evidence` or `fabricated_evidence` before sidecar exit (`_summary.md` does not commit while `fabricated_evidence` persists).
8. **Write line-level comments**: write `comments.md` grouped by severity (`blocker` / `major` / `minor` / `nit`) with heading `### <location> — scope: <preserve|expand|reduce>, <severity>` (`scope: preserve` | `scope: expand` | `scope: reduce`, #242):
   - **Dim 9 echo**: every cited Dim 9 instance becomes a `scope: reduce` entry.
   - **`scope: expand` trim-candidate rule**: additions ≥1 paragraph or ≥1 subsection without a named trim candidate or budget acknowledgement are **automatically downgraded from `major` to `minor`**.
   - **Version-drift echo (#746)**: each `DriftFinding` writes `### Document-wide — scope: reduce, major` (omitted cleanly when `findings` is empty).
   - **Finding hygiene — resolve locations before writing them (#749)**: verify every remediation anchor/path/quote in `comments.md` or `verdict.md` against the source (`rubric.md` §"Refs back-check (dim 3)") before emitting.
9. **Write `_summary.md`**: JSON-in-markdown with top-level blocks (`rubric`, `dimensions`, `lint`, `render_gate`, `summary_detail_consistency` [nesting `skeleton_derivation`], `scope_distribution` [top-level `{preserve, expand, reduce}`], `cross_thread_cite_consistency`, `strongman_back_check`, `recommendation_target_resolved`, `voice_grounding` [omitted completely — "the block is NOT emitted at all" — when inactive], `rubric_overrides`, `version_drift` [`VersionDriftResult`], `scorecard_lint`, `critical_flag`, `critical_flag_notes`). Also write `findings.md` subsections (`## Parity-lint findings (memo↔deck, optional)`, `## Summary-detail consistency findings`, `## Skeleton derivation findings`, `## Cross-thread cite consistency findings`, `## Strongman back-check findings`, `## Version drift findings`) using explicit skip shapes when inactive (`references/review-scoring-and-outputs.md`).

   ```markdown
   # Review summary

   ```json
   {
     "critic": "review",
     "for_version": <N>,
     "rubric": {
       "id": "anvil-memo-v2",
       "total": 44,
       "advance_threshold": 35,
       "dimensions": 9,
       "prior_rubric_id": null,
       "prior_rubric_inferred": "/40-legacy"
     },
     "dimensions": { ... },
     "lint": {
       "memo_image_refs": { "ran": true, "errors": 0, "warnings": 0, "errors_by_path": [], "warnings_by_path": [] },
       "refs_pdf_extraction": { "ran": false, "reason": "pdftotext not available", "remediation": "..." },
       "memo_deck_parity": {
         "ran": false,
         "deck_sibling": null,
         "reason": "no deck sibling found at portfolio root; parity check inactive",
         "warnings": 0,
         "infos": 0,
         "only_in_memo": [],
         "only_in_deck": [],
         "only_in_memo_economic": [],
         "only_in_memo_quarantined": [],
         "quarantine_violations": [],
         "warnings_by_token": [],
         "infos_by_token": []
       }
     },
     "render_gate": { "ran": true, "pages": 4, "page_cap": null, "compile_status": "ok", "pass": true, "errors": 0, "warnings": 0, "infos": 0, "findings_by_dimension": { "memo_compile_success": [], "memo_page_fit": [], "memo_overfull_check": [], "memo_image_refs_exist": [], "memo_placeholder_scan": [] }, "reasons": [] },
     "summary_detail_consistency": { "ran": true, "claims_enumerated": 4, "findings_count": 0, "findings": [], "critical_flag_candidate": false, "skeleton_derivation": { "ran": false, "reason": "no skeleton.md in version dir" } },
     "scope_distribution": { "preserve": 0, "expand": 4, "reduce": 3 },
     "cross_thread_cite_consistency": { "ran": false, "reason": "no cross-thread citations identified in <thread>.md" },
     "strongman_back_check": { "ran": false, "reason": "no strongman-for.md or strongman-against.md files found in resolved refs-dir list" },
     "recommendation_target_resolved": { "value": "undecided", "applied": true, "source": "project" },
     "voice_grounding": { "ran": true, "docs_loaded": ["/abs/path/VALUES.md"], "exemplars_quoted": 2 },
     "rubric_overrides": { "ran": false, "reason": "no rubric_overrides block on BRIEF.md documents entry" },
     "version_drift": { "ran": true, "current_version": 3, "prior_version": 2, "earliest_version": 1, "findings_count": 0, "findings": [] },
     "scorecard_lint": { "ran": true, "findings": [] },
     "critical_flag": false,
     "critical_flag_notes": []
   }
   ```
   ```

9b. **Emit `## Rubric version transition` in `findings.md` (#346)**: when `prior_rubric_id != "anvil-memo-v2"` or `prior_rubric_id == None` with prior sibling present (`/40-legacy`), note that scores across `/40` (or `/40-legacy`) → `/44` (`≥35/44`) are not directly comparable (observational only; omitted when matching or on iteration 1).
9c. **Emit `## Operator rejection` in `findings.md` (#754)**: when `<thread>.{N}/_progress.json.metadata.revision_mode` is `"operator_reject"` or `"operator_reject_plan_then_apply"`, quote `metadata.reject_reason` verbatim (observational prose with no score impact; #346 precedent).
10. **Write `verdict.md`** per `rubric.md`:
    - If `Verdict.NO_GO`, emit the NO-GO terminal block (`references/review-scoring-and-outputs.md#verdictmd-no-go-shape-559-vs-standard-shape`) and skip to step 11.
    - Otherwise write `Total: XX / 44`, `Decision: advance: true|false`, critical flags (lint, summary-detail, skeleton derivation, cross-thread cite, strongman, scorecard arithmetic), dimension summary table, and top 3 revision priorities (lead with critical flags and include ≥1 `scope: reduce` priority whenever dim 9 `< 4/4`; inactive at `4/4`).
    - **Outstanding dependencies (#841)**: when `outstanding_sources` is non-empty, list pending/resolved sources and note they hold `READY` without deducting score or setting critical flags.
11. **Update `_progress.json` and commit sidecar**: write `phases.review.state = done`, `completed = <ISO>` last in staging, then exit `staged_sidecar` / run `commit` to atomically rename staging → `<thread>.{N}.review/`.
12. **Report**: one-line status (`Reviewed <thread>.{N} → <thread>.{N}.review/ (XX/44, advance: ..., N critical flags)`).
12.5. **Update `.latest` convenience symlinks (YOU run this)**: `python3 .anvil/skills/memo/lib/latest_phase.py <thread-dir>` (`uv run --project .anvil ...` in consumer repos; non-blocking, preserves pinned symlinks, never hand-roll `ln -sfn`; `anvil/lib/snippets/version_layout.md` & `thread_state.md`).

## Idempotence, Notes & `_meta.json` Snippet

Completed reviews never re-run; interrupted `.tmp/` dirs are cleared by step 1's `cleanup_one_staging`. Be honest, distinguish assertion from research, and write actionable comments.

```json
{
  "critic": "review",
  "role": "memo-review.md",
  "started": "<ISO>",
  "finished": "<ISO>",
  "model": "<model-id>",
  "schema_version": 1,
  "scorecard_kind": "human-verdict",
  "rubric_id": "anvil-memo-v2",
  "rubric_total": 44,
  "advance_threshold": 35,
  "scorecard_lint": []
}
```

Shallow-merge `_progress.json` using ISO-8601 UTC timestamps (`anvil/lib/snippets/progress.md`, `scorecard_kind.md`, `timestamp.md`).

## Git sync (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in an installed consumer repo): if `.anvil/config.json` exists and `git.commit_per_phase` is `true`, end this phase: stage only the dirs this phase wrote, commit as `anvil(<skill>/<phase>): <thread>.{N} [<state>]`, push if `git.push` is `true`. Git failures warn and continue — never fail the phase. When the config or knob is absent, skip this step entirely (default off).

This phase's specifics:
- **Ordering**: after the staged-sidecar atomic rename (issue #350) lands `<thread>.{N}.review/`.
- **Staging target**: ONLY this command's own `<thread>.{N}.review/` sidecar.
- **Commit**: `anvil(memo/review): <thread>.{N} [REVIEWED]`.
