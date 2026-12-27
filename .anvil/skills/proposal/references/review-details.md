# proposal-review — Reference Details

Detailed contracts, fallbacks, calibration notes, and `_summary.md` field specifications for `proposal-review`. The primary execution procedure lives in [commands/proposal-review.md](../commands/proposal-review.md).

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
   - Confirm file count via `[ "$(ls -1 .<staging-dir> | wc -l)" -eq 6 ]` (avoid per-file `[ -f ]` under restricted-`stat` sandboxes).
   - `mv .<thread>.{N}.review.tmp <thread>.{N}.review` atomically, and stamp `_meta.json` with `"atomicity_fallback": "manual-mv"`.
   - (If an orchestrator harness blocks `Write` on `verdict.md`/`scoring.md`/`comments.md`, use a Bash heredoc into staging per `anvil/lib/snippets/critics.md`.)

### `--rescore-mode <rescore-id>` details (issue #368)
- Re-derives `final_dir` to `<thread>.{N}.review.rescore-<rescore-id>` (`staging_path_for` yields `.<thread>.{N}.review.rescore-<rescore-id>.tmp/`).
- Reads `prior_rubric_id` from `<thread>.{N}.review/_meta.json` (falling back to `--legacy-rubric` on pre-#346 legacy reviews).
- Stamps `_meta.json` with `rescore_state: "completed"`, `rescore_id: "<rescore-id>"` (overwriting `"scheduled"`), and preserves/adds `rescore_source: "anvil:rubric-rebackport"`.
- Never mutates `<thread>.{N}.review/`.

## Pre-flight & posture calibration details (steps 4b–5)

- **Render-gate (step 4b, `anvil/lib/render_gate/compile_and_gate`)**:
  - `tex_path`: `<thread>.{N}/proposal.tex`, `engine`: `"xelatex"`, `extra_source_paths`: `ResolvedTex.files` children from step 4, `page_cap=None` (recommended 4–20 pages in `SKILL.md`; overridable via `<thread>/.anvil.json` `render_gate.page_cap`), `overfull_threshold_pt=5.0`, `placeholder_patterns=None`.
  - First-compile semantics: `proposal-audit` does not compile and `proposal-figures` runs after `READY`. Degrades gracefully on `compile_status="unavailable"` when `xelatex` is absent. Writes `_gate.json`; failed gate emits `render_gate_<dim>` critical flags (`Verdict.BLOCK`).
- **`recommendation_target` calibration (step 4j / step 5, issue #356)**:
  - `load_recommendation_target(<thread_dir>)` never raises (missing/malformed/unknown → `None`).
  - Calibrates **dim 8 (Open decisions, weight 4)** rather than dim 1 (*Intent / requirements clarity*). When `"undecided"`, score dim 8 on (a) enumeration of open architectural/scope/cost decisions, (b) named stakes/branch implications, and (c) falsifiability (what pilot/vendor quote/survey/permit/load test settles each decision) per `rubric.md` §"Dim 8 — `recommendation_target: undecided` calibration" (5/5→0/5 mapped to cap 4). Inert when `None` / `"invest"` / `"pass"` / `"conditional"`.
- **`cost_basis` calibration (step 4k / step 5, issue #840)**:
  - `load_cost_basis(<thread_dir>)` never raises (missing/malformed/unknown → `None`, reading identically to `"quoted"`). Orthogonal to `customer_kind`.
  - `"quoted"` / `None`: standard vendor-sourced basis required.
  - `"estimated"`: apply `rubric.md` §"Dim 6 — `cost_basis` calibration" (full weight requires every priced figure captioned as an estimate with a named, internally-consistent basis and correct arithmetic; unsourced figures are NOT a defect).
  - `"none"`: full weight by default; deduct only for stray un-deferred priced claims outside §10 Open Decisions.
- **Pending-marker gate (step 4l, issue #841)**:
  - `--body proposal.tex` is required to select the entry file. The gate also covers every file it includes, including figure standalones.
  - `pending_dependency` never deducts dimension scores and never forces `advance: false`; `ready = advance AND (step 4l pending gate passed)` holds `REVIEWED` (not `READY`) while active `[PENDING <source>]` markers remain.
  - When `uv` is unavailable, start at `proposal.tex` and follow each active `\input` or `\include` recursively in reading order, including the brace-less `\input` form. Default to `.tex` and try the entry directory first, then the including directory. Visit each resolved file once and ignore commented-out includes. Scan for `[PENDING <source>]` and `[PENDING: <source>]` outside code spans, fenced examples, and LaTeX comments. A bare `[PENDING]` has no source and does not gate. A `pending_marker` lint-disable directive covers its line and the immediately following line in the same file. List each active marker with its file and line in `verdict.md`, hold the terminal gate, and record the fallback in `comments.md`.

## `_summary.md` field contracts & `## Rubric version transition` (step 9b)

- **`rubric` block (issue #346)**: `id` (`"anvil-proposal-v2"`), `total` (`44`), `advance_threshold` (`35`), `dimensions` (`9`), `prior_rubric_id` (present when `<thread>.{N-1}.review/` exists; `null` if legacy pre-#346; omitted on iteration 1), `prior_rubric_inferred` (`"/40-legacy"` when `prior_rubric_id == null` and prior sibling exists).
- **`recommendation_target_resolved` (issue #356)**: top-level sibling `{ "value": <"invest"|"pass"|"conditional"|"undecided"|null>, "applied": <bool> }` (`applied: true` iff `value == "undecided"` and dim 8 calibration ran). Does NOT participate in `critical_flag`. Consumers tolerate absence on legacy reviews as `{value: null, applied: false}`.
- **`cost_basis_resolved` (issue #840)**: top-level sibling `{ "value": <"quoted"|"estimated"|"none"|null>, "applied": <bool> }` (`applied: true` iff `value` in `{"estimated", "none"}` and dim 6 calibration ran). Does NOT participate in `critical_flag`. Consumers tolerate absence as `{value: null, applied: false}`.
- **Mixed-rubric transition note**: when `prior_rubric_id` differs from `"anvil-proposal-v2"` or a prior sibling lacks `rubric_id`, append `## Rubric version transition` at the bottom of `comments.md` (or `findings.md`):
  > **Rubric version transition.** This iteration was scored against `anvil-proposal-v2` (/44, ≥35); the prior iteration at `<thread>.{N-1}.review/` was scored against `anvil-proposal-v1` (/40, ≥32) [or `/40-legacy`]. The score delta `<prior_total>/40 → <current_total>/44` is NOT directly comparable — the threshold pool, dimension count, and weighted contributions all changed. A downstream consumer reading the delta SHOULD treat the prior score as advisory only and re-anchor on the current iteration's `<current_total>/44` against the `≥35/44` threshold.
