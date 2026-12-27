---
name: memo-revise
description: Reviser command for the memo skill. Reads the latest version + all critic siblings and produces the next version with a changelog mapping critic notes to revisions.
---

# memo-revise — Reviser

**Role**: reviser (`N parallel critics, one reviser`).
**Reads**: latest `<thread>.{N}/` and ALL `<thread>.{N}.*/` critic siblings (`.review/`, `.audit/`, `.critic/`, ...).
**Writes**: `<thread>.{N+1}/` containing `skeleton.md` (updated first — #752), `<thread>.md`, `exhibits/`, `changelog.md`, and `_progress.json`.

For extended flag compositions, `plan.md` formats, BRIEF passthrough fields, and `_progress.json` schemas, see [references/revise-flags-and-plan-mode.md](../references/revise-flags-and-plan-mode.md) and [references/revise-outputs-and-schemas.md](../references/revise-outputs-and-schemas.md).

## Skeleton-first revision (issue #752)

`skeleton.md` records communicative intent (`memo-draft` step 5f):
1. **Structure/claims change** — edit `<thread>.{N+1}/skeleton.md` BEFORE `<thread>.md` and log a `> Skeleton diff:` note in `changelog.md`.
2. **Line-level revision only** — carry `skeleton.md` over verbatim.
3. **Prior version has no skeleton** — reconstruct one from the prior body first (recommended, opt-in; absence never blocks).

## Inputs & Outputs

- **Inputs**: `<thread>` slug, highest `<thread>.{N}/<thread>.md`, ALL `<thread>.{N}.<critic>/` siblings (`.review/` required), optional directives (`<thread>/REVISION_DIRECTIVE.md`, `<thread>/_directives/v{N+1}.md`), and `<project>/BRIEF.md` matching `documents:` entry.
- **Outputs**: `<thread>.{N+1}/` (`skeleton.md`, `<thread>.md`, `exhibits/`, `changelog.md`, `_progress.json`).

## CLI flags

- **`--scope <level>` (default `important`)**: severity filter (`critical-only` | `important` | `all`). Critical flags, sub-threshold dimension lifts (`≥35/44`), and prior convictions (`declined`, `addressed (judgment-held)`) are ALWAYS in scope regardless of `--scope`.
- **`--polish "<reason>"` (optional)**: per `anvil/lib/snippets/directed_revision.md` (#201/#691). Bypasses step 4 (`Verdict pre-check`) ONLY to polish an `advance: true` + 0-critical memo (sub-threshold dimensions + `nit`/untagged comments). Required non-empty reason (`""` / whitespace rejected), stored verbatim in `metadata.revise_force_reason` (`metadata.revision_mode = "polish"`), quoted verbatim in `changelog.md`. Mirrors deck's `iteration_cap_rationale` guard; requires a fresh review, honors step 3 cap (`BLOCKED` notice), and is single-pass (never loops). `--polish --scope=critical-only` logs a degenerate warning and produces a no-op `<thread>.{N+1}/`.
- **`--plan` / `--apply` (optional, mutually exclusive — #243)**: two-phase preview via `<thread>.{N+1}.plan/plan.md` (`templates/plan.md.template`, with aggregate footer `Target-length flag`: `within_target` / `exceeds_max` / `under_min` / `no_target`). `--apply` rejects stale or invalid plans untouched (pointing to `--plan` re-run remediation) if: (1) no matching plan exists, (2) stale review (`verdict.md` mtime > `plan.md` mtime), (3) new `<thread>.{N}.<critic>/` sibling not in `critic_siblings_at_plan_time`, (4) `plan.md` age > `plan_max_age_days` (default 7), or (5) `<thread>.{N+1}/<thread>.md` already exists.
- **`--override-no-go "<reason>"` (#559)**: bypasses ONLY step 4's `Verdict: NO-GO` refusal with required non-empty reason (`no_go_overridden = true`, `no_go_override_reason`); per-version, not sticky. Mutually exclusive with `--polish` and `--reject`.

### `--reject "<reason>"`

Reopens an `advance:true` + `0-critical` version (#754) by bypassing ONLY step 4 (`Verdict pre-check`): step 3 (iteration-cap check) still applies and step 1 (review-exists check) still applies, remaining single-pass. Unlike `--polish`, `--reject` grants the **full revision-plan contract**, may **restructure substantively** (new skeleton, reordered thesis/argument), and consumes all critic siblings, `_directives/v{N+1}.md`, and `BRIEF.md`. Reject `--reject` without a value, `--reject ""`, and `--reject "   "`. Records `metadata.revision_mode = "operator_reject"` and `metadata.reject_reason` (stored verbatim, no trimming / normalization / truncation; audit-trail-only, not scored, no state-machine impact at the reviser). Mutually exclusive with BOTH `--polish` (`--reject` + `--polish`) and `--override-no-go` (`--reject` + `--override-no-go`). **Composition with `--scope` / `--plan` / `--apply`**: `--reject` composes with `--scope` (though the reject reason is not subject to the `--scope` filter) and `--plan`/`--apply` (`operator_reject_plan_then_apply`; `--apply` reads the reason from the plan header so the operator does NOT re-pass `--reject`).

See [references/revise-flags-and-plan-mode.md](../references/revise-flags-and-plan-mode.md) for plan table format, per-item decline syntax, and flag combinations.

## Procedure

### Step 0a. `--plan` dispatch

1. Validate mutual exclusions (`--plan` + `--apply`). Reject `--reject` + `--polish` and `--reject` + `--override-no-go` as mutually exclusive, and reject missing/empty reasons.
2. Discover highest `<thread>.{N}/` with fresh review (`verdict.md`), then run per-critic cleanup `anvil/lib/sidecar.py::cleanup_one_staging(<thread>.{N+1}.plan)` (removes stale leading-dot `.<thread>.{N+1}.plan.tmp/` without touching siblings — #350/#376).
3. Run step 3 (`Iteration cap check`) and step 4 (`Verdict pre-check`, bypassed by `--polish`/`--reject`). Overwrite existing `plan.md` if present.
4. Read step 6 inputs and build step 7 plan, assigning each row's `Mode` (one of `added` / `restructured` / `removed` / `moved-to-exhibit` — may be edited by the operator before `--apply`) and computing the aggregate footer (`Target-length flag`: `within_target` | `exceeds_max` | `under_min` | `no_target`).
5. **Write plan sidecar atomically** via `anvil/lib/sidecar.py::staged_sidecar(final_dir=<thread>.{N+1}.plan, required_files=["plan.md", "_meta.json", "_progress.json"])` (#350). Write `plan.md`, `_meta.json` (`scorecard_kind: "planner"`), and `_progress.json` (`phases.plan.state = "done"`, `critic_siblings_at_plan_time`, `original_plan_row_ids` — written last):
   - **Non-Python-driver ordering (#645):** use `python -m anvil.lib.sidecar` (or `uv run --project .anvil python -m anvil.lib.sidecar`) `cleanup` → `stage` → write all files in `.tmp/` → `commit --required plan.md,_meta.json,_progress.json`. Last resort without `python`/`uv`: `rm -rf` stale `.tmp/`, stage all files, verify count, `mv` atomically, and record `"atomicity_fallback": "manual-mv"` in `_meta.json`.
6. Report `Planned <thread>.{N+1}/ → <thread>.{N+1}.plan/plan.md ...` and exit without producing `<thread>.{N+1}/memo.md` (no `<thread>.{N+1}/memo.md` is written).

### Step 0b. `--apply` dispatch

1. Validate flags and locate `<thread>.{N+1}.plan/plan.md`; enforce all five validity/staleness checks (no matching plan, stale review via `verdict.md` mtime > `plan.md` mtime, new critic sibling vs. `critic_siblings_at_plan_time`, `plan_max_age_days` default 7, target already exists) — on failure, reject untouched and advise re-running `--plan`.
2. Parse `plan.md`: read `Revision mode` + verbatim operator reason (note the operator does NOT re-pass `--polish` on `--apply`, and `--apply` reads the reason from the plan header so the operator does NOT re-pass `--reject`), read the `Mode` cell for each accepted row, and honor all three rejection shapes verbatim (`<!-- declined: <reason> -->`, row deletion matched via `original_plan_row_ids` → `Resolution: declined — removed from plan`, or `Priority = declined` + `[declined: <reason>]` in `Summary`).
3. Initialize `_progress.json` with `revision_mode` (`"plan_then_apply"` | `"polish_plan_then_apply"` | `"operator_reject_plan_then_apply"`), resume at step 6–10 honoring confirmed `Mode` cells and declined items (`Resolution: declined — <reason>` verbatim), prepend mode header note, and report the same status line as the default path with `(via plan)` appended.

### Default path (no flags)

The **default no-flag path** remains the unchanged legacy **11-step** procedure (Steps 0a/0b dispatch first only when `--plan` or `--apply` is passed).

1. **Discover state**: find highest `N` with `<thread>.{N}/<thread>.md` and `<thread>.{N}.review/verdict.md` (else exit with `"no review to revise against"`).
2. **Resume check**: if `<thread>.{N+1}/_progress.json.revise.state == done` and `<thread>.md` + `changelog.md` exist, exit early.
3. **Iteration cap check**: resolve effective `max_iterations` (first match wins) via `anvil/skills/memo/lib/project_brief.py::load_project_brief` + `ProjectBrief.document_for_slug(slug)` paired override (`max_iterations >= 4` AND non-empty `iteration_cap_rationale` — propagate parser `ValueError` on malformed override), else `<thread>.{N}/_progress.json.metadata.max_iterations`, else `project_brief.DEFAULT_MAX_ITERATIONS` (`4`). If `N + 1 > effective_max_iterations`, exit with §"BLOCKED notice".
4. **Verdict pre-check**: check `anvil/lib/critics.py::parse_memo_verdict_no_go` first — if `NO-GO` and `--override-no-go` absent, refuse untouched (`parse_memo_verdict_kill_rationale` summary). Otherwise parse `verdict.md` and resolve the **advance threshold**: the cutoff `verdict.md` itself states (`anvil/lib/critics.py::parse_memo_verdict_threshold`), else the review's `_meta.json` `advance_threshold`, else `35`. Exit (`READY`, no revision needed) only when `advance == true`, 0 critical flags AND `Total` (`parse_memo_verdict_total`) at or above the threshold all hold, and neither `--polish` nor `--reject` was passed. A total below the threshold is not `READY` whatever the `Decision:` line says (#1752): treat it like `advance: false` and proceed to step 5, lifting the sub-threshold dimensions in step 7. This is the rule `anvil/lib/critics.py::_adapt_memo_legacy` already applies (it compares the total to the threshold before reading the `Decision:` hint), consistent with `commands/memo-review.md` step 7 and its step 7b `advance_inconsistent` check. When `verdict.md` states no `Total`, `advance == true` with 0 critical flags decides, as in the adapter. **`--polish` / `--reject` bypass:** when `--polish` or `--reject` IS passed with a verified non-empty reason, step 4 is skipped; proceed to step 5.
5. **Initialize `_progress.json`**: write `phases.revise.state = in_progress`, `started = <ISO>`, `metadata.iteration = N+1`, `metadata.max_iterations`, `metadata.iteration_cap_rationale`, resolved `metadata.target_length_resolved` (for `N+1`), `metadata.scope`, and `metadata.revision_mode` (`"normal"` | `"polish"` + verbatim `revise_force_reason` | `"operator_reject"` + verbatim `reject_reason`), or `no_go_overridden = true` + `no_go_override_reason` when `--override-no-go` ran. Shallow-merge per `anvil/lib/snippets/progress.md`.
6. **Read inputs**:
   - Prior `<thread>.md`, `exhibits/`, `<thread>.{N}.review/{verdict,scoring,comments}.md`, and all other `<thread>.{N}.<critic>/` siblings.
   - Optional directives: `<thread>/REVISION_DIRECTIVE.md` and `<thread>/_directives/v{N+1}.md` (newer wins on conflict; never bypasses critical flags/`--scope`/`≥35`).
   - `<project>/BRIEF.md` matching `documents:` entry: resolve `target_length_overrides["<N+1>"]` (`"overrides.<N+1>"`) → `target_length` (`"default"`) → unset (`"none"`), converting `pages` at 600 words/page (malformed → no target; prevents drift vs. `memo-review`). If set, inject verbatim into prompt: **"Target length: <min>–<max> words (~<min_pages>–<max_pages> pages at 600 words/page). Treat as a soft budget — when expanding to address reviewer notes, prefer earning the space over padding; when tightening, cut filler before substance."** Also persist `render_engine_requested`, `latex_header_includes_resolved`, `render_template_requested`, `render_lua_filters_requested`, and `render_metadata_requested` if declared (`references/revise-outputs-and-schemas.md`).
   - **Voice grounding docs (#461)**: if `voice:` is declared in `<project>/BRIEF.md`, run `anvil/lib/project_brief/voice.py::resolve_voice_docs(<project_dir>)` and preserve voice signatures praised by the reviewer (`anvil/lib/snippets/voice_grounding.md`).
7. **Build a revision plan** (applying `--scope` from step 5):
   - **Ranked #1 (if `--reject`)**: verbatim `reject_reason`, ranked above every critic finding (unfiltered by `--scope`).
   - **Always include**: critical-flag findings, sub-threshold dimension lifts (`≥35` gate), and prior convictions (`declined`, `addressed (judgment-held)`).
   - **Filter `comments.md`**: `--scope critical-only` (none), `--scope important` (`blocker` + `major`; defer `minor` + `nit`), `--scope all` (all). Log deferred items for step 9.
   - **Findings are leads, not evidence (#749):** any citation, anchor, or quote inside a `comments.md` finding, `verdict.md` flag, `.audit/`/`.critic/` note, or directive is a LEAD — verify against the actual source file at write time (`rubric.md` §"Refs back-check (dim 3)" discipline). Write the verified value, never an unverified review citation.
   - Reconcile conflicting sibling notes explicitly.
   - **Choose a resolution mode per planned change (#748)** (`added` | `restructured` | `removed` | `moved-to-exhibit`). Inject verbatim into prompt: **"For each finding, consider `removed` before `added` — many findings (overreach, contradiction, scope, redundancy) are better resolved by deletion than by qualification. A plan that resolves every finding by `added` should be re-examined before applying."**
8. **Update `skeleton.md`, then produce `<thread>.md`** at `<thread>.{N+1}/`: write/carry `skeleton.md` first (`phases.skeleton.state = done`), expand into `<thread>.md` addressing every planned change without regressing strong sections, and carry/update `exhibits/`.
9. **Write `changelog.md`**:
   - **Net-delta header (#748, audit-trail only; no new gating):** `words: <before> → <after> (<signed delta>)` (e.g. `words: 3417 → 3597 (+180)`) and `bold spans: <before> → <after> (<signed delta>)` (e.g. `bold spans: 122 → 136 (+14)`).
   - **Skeleton-diff note (#752):** `> Skeleton diff: ...` (verbatim carry, reconstruction, or claim-tree diff).
   - **Mode / directive / correction headers:** Polish-pass header (`> Polish pass — revision_mode: polish. Operator reason: <verbatim>.`) OR **Reject-pass header note** (`> Operator reject — revision_mode: operator_reject. Operator reason: <verbatim>.`, first table row `operator (--reject)`) — the reject-pass header note and the polish-pass header note are mutually exclusive; `> Consumed ...` if directive read; **Review-supplied citation correction note (#749)** blockquote/row when verification corrected a review-supplied location/quote (absent by default when clean).
   - **Resolutions table:** `Resolution: <mode> — <change>` (e.g. `Resolution: removed — cut ...`, audit-trail only with no new gating), `Resolution: declined — <reason>`, or `Resolution: addressed (judgment-held) — <mode> — <judgment>` (`<mode>` in `added`|`restructured`|`removed`|`moved-to-exhibit`).
   - **Deferred section (non-`all` scopes):** `## Deferred to next iteration (scope: <level>)` listing deferred items (written even when 0 entries under `important`/`critical-only`; omitted under `all`).
   See [references/revise-outputs-and-schemas.md](../references/revise-outputs-and-schemas.md#changelogmd-structure--stacking-order-step-9) for worked examples.
9.7. **Render the revised body to PDF (non-blocking — YOU run this)**:
     `python3 .anvil/skills/memo/lib/render_phase.py <thread>.{N+1}/` (in-repo: `anvil/skills/memo/lib/render_phase.py`, or via `uv run --project .anvil ...`) — canonical `memo-render` path (`commands/memo-render.md`). Sub-step of `REVISED` (not a new state, #190/#472); always exits 0 even if pandoc/weasyprint is unavailable.
9.8. **Update the `.latest` convenience symlinks via `latest_phase.py` (YOU run this)**:
     `python3 .anvil/skills/memo/lib/latest_phase.py <thread-dir>` (#288/#473; non-blocking, preserves pinned symlinks, never hand-roll `ln -sfn`).
10. **Update `_progress.json`**: set `phases.revise.state = done`, `phases.revise.completed = <ISO>`.
11. **Report**: `Revised <thread>.{N} → <thread>.{N+1}/ ([polish pass; |operator reject; ]scope: <level>; addressed M notes, deferred P to next iteration, declined D[; via plan])`.

## Idempotence and convergence

Completed revisions (`revise.state == done` + `<thread>.md` + `changelog.md`) never re-run; crashed runs resume after clearing partial output. Loop with `memo-review` until `READY` (`advance: true` with a total at or above the threshold, step 4) or `N + 1 > max_iterations` (`BLOCKED`).

### BLOCKED notice

When step 3 triggers (`N + 1 > effective_max_iterations`), exit without writing `<thread>.{N+1}/` and print:
1. `BLOCKED — <thread>.{N} hit the iteration cap (max_iterations=<N>). Human review required.`
2. `Trajectory: v1=... (advance=false, ...); gap to advance threshold ≥35.`
3. If `metadata.iteration_cap_rationale` is unset/null (**Override pointer**): `Override available — see anvil/skills/memo/SKILL.md §"Per-document override contract". Required fields on <project>/BRIEF.md documents: max_iterations (int ≥ 4) AND iteration_cap_rationale (non-empty string).`
4. If `metadata.iteration_cap_rationale != null`: print full rationale verbatim and note `This thread is already at its elevated cap (max_iterations=<N>).`

## Notes for the reviser agent

- **Do not regress** on previously strong sections.
- **Critical flags trump everything — ONE exception (#841):** address every critical flag except `pending_dependency` (`<thread>.{N}.pending/`). **NEVER fabricate a value** to clear a `[PENDING <source>]` marker — carry it forward verbatim until real data resolves it (thread holds at `REVIEWED`, clearing `Resolution: pending — <source> not yet resolved; marker carried forward`).
- **Convictions ledger:** carry forward or explicitly reverse `declined` and `addressed (judgment-held)` entries across `--scope` levels.
- **`.latest` symlinks:** `memo-revise` **never reads** `<thread>.latest` for inputs (always enumerates digit-`N` dirs); update only via step 9.8 `latest_phase.py`.

## `_progress.json` snippet

Version dir records `version: 1`, `thread`, `phases.revise`, `phases.skeleton`, and `metadata` (`iteration`, `max_iterations`, `iteration_cap_rationale`, `revised_from`, `scope`, `target_length_resolved`, optional `revision_mode` / `revise_force_reason` / `reject_reason` / `no_go_overridden`). Plan sibling records `for_version`, `phases.plan`, `metadata.critic_siblings_at_plan_time`, `metadata.original_plan_row_ids`. See [references/revise-outputs-and-schemas.md](../references/revise-outputs-and-schemas.md#_progressjson-metadata-contracts).

## Git sync (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in an installed consumer repo): if `.anvil/config.json` exists and `git.commit_per_phase` is `true`, end this phase: stage only the dirs this phase wrote, commit as `anvil(<skill>/<phase>): <thread>.{N} [<state>]`, push if `git.push` is `true`. Git failures warn and continue — never fail the phase. When the config or knob is absent, skip this step entirely (default off).

This phase's specifics:
- **Ordering**: after `_progress.json` records `revise: done` (`default`/`--apply`), or after the plan sidecar's staged-sidecar atomic rename (`--plan`, issue #350).
- **Staging target**: ONLY `<thread>.{N+1}/` (default/`--apply`) or `<thread>.{N+1}.plan/` (`--plan`).
- **Commit**: `anvil(memo/revise): <thread>.{N+1} [REVISED]` (or current derived state for `--plan`).
