# report-review — Reference Details

Detailed contracts, fallbacks, conditional `_summary.md` block examples, and rubric-version-transition templates for `report-review`. The primary execution procedure lives in [commands/report-review.md](../commands/report-review.md).

## Non-Python-driver sidecar fallback & `--rescore-mode` details (step 3)

### CLI shim & manual `mv` fallback (issue #645)
1. **Primary — `python -m anvil.lib.sidecar` CLI shim** (prefix `uv run --project .anvil` in installed repos):
   - `cleanup <thread>.{N}.review` — parallel-safe stale `.tmp` sweep (step 1, issue #376).
   - `stage <thread>.{N}.review` — prints `.<thread>.{N}.review.tmp/` (refuses if final dir exists).
   - Write all 6 required files (`verdict.md`, `scoring.md`, `comments.md`, `_summary.md`, `_meta.json`, `_progress.json`) into staging.
   - `commit <thread>.{N}.review --required verdict.md,scoring.md,comments.md,_summary.md,_meta.json,_progress.json` — verifies manifest and atomically renames staging → final.
2. **Last resort — manual `mv`-based staging** (when `python`/`uv` is unavailable):
   - Sweep leftover `rm -rf .<thread>.{N}.review.tmp/`.
   - `mkdir .<thread>.{N}.review.tmp/` and write all required files (`_progress.json` last).
   - Confirm file count via `[ "$(ls -1 .<staging-dir> | wc -l)" -eq 6 ]` (avoid per-file `[ -f ]`, which can false-negative under restricted-`stat` sandboxes).
   - `mv .<thread>.{N}.review.tmp <thread>.{N}.review` atomically, and stamp `_meta.json` with `"atomicity_fallback": "manual-mv"`.
   - (If an orchestrator harness blocks `Write` on `verdict.md`/`scoring.md`/`comments.md`, use a Bash heredoc into staging per `anvil/lib/snippets/critics.md`.)

### `--rescore-mode <rescore-id>` details (issue #368)
- Re-derives `final_dir` to `<thread>.{N}.review.rescore-<rescore-id>` (`staging_path_for` yields `.<thread>.{N}.review.rescore-<rescore-id>.tmp/`).
- Reads `prior_rubric_id` from `<thread>.{N}.review/_meta.json` (falling back to `--legacy-rubric` on pre-#346 legacy reviews).
- Stamps `_meta.json` with `rescore_state: "completed"`, `rescore_id: "<rescore-id>"` (overwriting `"scheduled"`), and preserves/adds `rescore_source: "anvil:rubric-rebackport"`.
- Preserves the ≥39/44 threshold and never mutates `<thread>.{N}.review/`.

## Pre-flight & grounding details (steps 4–4g)

- **Customer context (`customer_context.py::load_context`, issue #429)**: loads `<customers_dir>/<slug>/context.yaml` (override via `.anvil/config.json` `report.customers_dir`). Missing/malformed `context.yaml` keeps tier ACTIVE and logs `ContextError` as a `major` finding (never silent skip/crash). `topics_to_avoid` feeds the critical-flag check in step 6 (parallel to `report-audit`'s `audit_disclosure_topic_violation`).
- **Audience class (`audience_class.py::resolve_audience_class`, issue #450)**: closed vocabulary `commercial | defense | internal` (`_project.md` override → customer `context.yaml` default → absent). Out-of-vocabulary `bad-value` → `major` finding. When `defense`, check `<thread>.{N}/_progress.json` `phases.figures.audience_class_resolved` and `audience_boilerplate`; missing defense distribution statement (`assets/audience/defense.md`) triggers a step-6 critical flag (`commercial`/`internal` have no mark enforcement).
- **Render-gate (step 4b, `anvil/lib/render_gate/`)**: `pdf_path=<thread>.{N}/report.pdf`, `log_path=<thread>.{N}/.report-build.log` (when LaTeX; currently `report-figures` emits no `.report-build.log`, and any future persistent log MUST use `--redact-home` / `redact_home=True` per issue #1534), `source_paths=[<thread>.{N}/report.md]`, `page_cap=None` (overridable via `.anvil.json` `render_gate.page_cap`), `overfull_threshold_pt=5.0`, `engine="pandoc"` when pandoc (skips overfull-box check). Absent `report.pdf` fails open with stdout notice. Failed gate writes `_gate.json` and emits `CriticalFlag` via `to_review(...)`.
- **PDF freshness check (step 4c, `pdf_freshness.py::check_pdf_freshness`)**:
  - Missing `report.pdf`: `major` Dim 7 finding (`evidence_span: "<thread>.{N}/report.pdf"`, `suggested_fix: "Run report-figures <project>/<thread>"`), cap Dim 7 at `2/4`.
  - Stale `report.pdf` (mtime older than `report.md`): `major` Dim 7 finding (`evidence_span: "<thread>.{N}/report.pdf (mtime: <ISO>) older than <thread>.{N}/report.md (mtime: <ISO>)"`, `suggested_fix: "Re-run report-figures to refresh the deliverable"`), cap Dim 7 at `2/4`.
  - Does not set a `critical_flag`.
- **Author & subject voice grounding (steps 4d–4e, issues #461, #578, #613)**:
  - Author tier (`resolve_voice_docs`): project-root first, then `.anvil/` consumer-root. Missing docs → `major` finding (tier stays ACTIVE). Subject tier (`resolve_subject_voice_docs`): independent opt-in tier for engagement-narrative dialogue/quotes; owns cadence fidelity only (substance belongs to `report-audit`).
- **Pending-marker gate (step 4f, issue #841)**: `--body report.md` is required because `report.md` does not match `<slug>.md`/`main.tex`. `pending_dependency` is non-blocking (filtered by `convergence.blocking_critical_flags`) and never deducts dimension scores; `AUDITED` gate is enforced in `report-audit`. Manual fallback when `uv` is unavailable: scan `report.md` for `[PENDING <source>]` / `[PENDING: <source>]` (never bare `[PENDING]`), list in `verdict.md` without fabricating values, and log fallback in `comments.md`.
- **Evidence drift (step 4g, issue #857)**: compares `BRIEF.md` and `refs/**` mtimes against `metadata.evidence_snapshot`. Advisory only (`verdict.md` note on `EVIDENCE-DRIFT`; silent on `CLEAN`/`NO-SNAPSHOT`/missing `uv`).

## `_summary.md` conditional blocks & `## Rubric version transition` templates (steps 9–9b)

### `_summary.md` conditional blocks (no-`ran:false` convention)
Omit inactive blocks completely:
- **`voice_grounding` (step 4d active, issues #461, #578)**:
  ```json
  "voice_grounding": {
    "ran": true,
    "docs_loaded": ["/abs/path/VALUES.local.md", "/abs/path/STYLE_GUIDE.md"],
    "exemplars_quoted": 2
  }
  ```
  (Include `"missing": [...]` when declared docs were missing.)
- **`subject_voice_grounding` (step 4e active, issue #613)**:
  ```json
  "subject_voice_grounding": {
    "ran": true,
    "subjects": [
      {"name": "acme-cto", "corpus_files_loaded": 6, "voice_doc_loaded": true, "exemplars_quoted": 2, "lines_flagged": 1}
    ]
  }
  ```
  (Include `"missing": [...]` on any subject with declared-but-missing files.)

### `## Rubric version transition` in `verdict.md` (step 9b, issue #346)
Emit when `prior_rubric_id` differs from `"anvil-report-v2"` or when a prior sibling lacks `rubric_id`; omit when matching or on iteration 1:
- **Different stamped `rubric_id`**:
  > This iteration was scored against `anvil-report-v2` (/44, ≥39); the prior iteration at `<thread>.{N-1}.review/` was scored against `anvil-report-v1` (/40, ≥35). The score delta `<prior_total>/40 → <current_total>/44` is NOT directly comparable — the threshold pool, dimension count, and weighted contributions all changed. A downstream consumer reading the delta SHOULD treat the prior score as advisory only and re-anchor on the current iteration's `<current_total>/44` against the `≥39/44` threshold.
- **Legacy pre-#346 prior sibling** (no `rubric_id` stamped):
  > This iteration was scored against `anvil-report-v2` (/44, ≥39); the prior iteration at `<thread>.{N-1}.review/` predates per-review rubric version stamping (issue #346) and was scored against `/40-legacy` — the rubric this skill shipped before the `/40 → /44` migration (likely `anvil-report-v1`, /40, ≥35). The score delta `<prior_total>/40-legacy → <current_total>/44` is NOT directly comparable — the threshold pool, dimension count, and weighted contributions all changed. A downstream consumer reading the delta SHOULD treat the prior score as advisory only and re-anchor on the current iteration's `<current_total>/44` against the `≥39/44` threshold.
