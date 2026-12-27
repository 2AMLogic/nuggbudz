# anvil:memo — Overrides, Length Targets, Rendering & Lint Reference

Detailed contracts and worked examples for per-document overrides, revision flags (`--polish`, `--reject`, `--plan`/`--apply`), length targets, rendering, pre-flight lints, and `rubric_overrides` examples. The primary skill contract lives in [SKILL.md](../SKILL.md).

## Per-document override contract (`max_iterations` + `iteration_cap_rationale`, #349)

- Validated strictly at parse time (`anvil/skills/memo/lib/project_brief.py` `_validate_max_iterations` and `_validate_paired_iteration_cap_override`):
  - Both set with `max_iterations >= 4` and non-empty `iteration_cap_rationale` → honored (sticky raise until BRIEF edited; mirrored to `_progress.json.metadata`; surfaced verbatim in `memo-revise` BLOCKED notice).
  - Unbalanced pair (either key without the other), empty rationale, or `max_iterations < 4` (`DEFAULT_MAX_ITERATIONS`) → raises `ValueError` (never silently degrades, unlike deck's lenient `.anvil.json`).
  - Per-version overrides (`max_iterations.overrides.v{N}`) remain unsupported in v1.

## Operator revision modes (`--polish`, `--reject`, `--plan`/`--apply`)

- **`--polish "<reason>"` (#201)**: bypasses step 4 (`advance:true` refusal) ONLY; iteration cap (step 3) and fresh-review checks still apply. Single-pass; targets sub-threshold `scoring.md` notes, `nit`/untagged `comments.md` items, and critic siblings. Records `metadata.revision_mode = "polish"` and `metadata.revise_force_reason = "<verbatim>"` (non-empty required).
- **`--reject "<reason>"` (#754)**: bypasses `advance:true` refusal, unlocks the **full** revision-plan contract (can restructure skeleton/thesis), ranks reject reason as top finding, and records `metadata.revision_mode = "operator_reject"` + `metadata.reject_reason = "<verbatim>"`. Mutually exclusive with `--polish` and `--override-no-go`. Next `memo-review` emits `## Operator rejection` in `findings.md` (observational only).
- **`--plan` / `--apply` (#243, #748)**: `--plan` writes `<thread>.{N+1}.plan/plan.md` (`templates/plan.md.template`) with `Mode` (`added | restructured | removed | moved-to-exhibit`) and target-length footer (`within_target | exceeds_max | under_min | no_target`). Operators reject rows in place (`<!-- declined: <reason> -->`, row deletion, or `Priority: declined [declined: <reason>]`). `--apply` refuses if missing, stale verdict mtime, new critic sibling, age > `plan_max_age_days` (default 7), or target version exists. Composes with `--polish` (`"polish_plan_then_apply"`).

## Length targets & `words_per_page` (#121, #145, #742)

- Range shape: `{ words: [min, max] }`, `{ pages: [min, max] }` (converted at **600 words/page**), or `{ slides: [min, max] }` (`deck`/`slides` only; terminal unit). Strict validation in `project_brief.py` (`ValueError` on malformed/both-set/`min > max`).
- Resolution order (`target_length_resolved` with `source`): `target_length_overrides["<N>"]` (`"overrides.<N>"`) → `target_length` (`"default"`) → `"none"`. Drafter/reviser write it; reviewer reads it to avoid BRIEF-edit drift.
- Advisory `render_gate` `memo_page_fit` uses 600 wpp default (future `render_gate.words_per_page` BRIEF knob queued; non-numeric/`<=0` falls back to 600 wpp).

## Rendering & pre-flight lints

- **`memo-render` (#190, #472, #941)**: non-blocking sub-step of `DRAFTED`/`REVISED` (`render_phase.py` exits 0 on all failure modes); `<thread>.pdf` is one-way derived and never hand-edited. Runs 6-dim `render_gate.gate(kind="memo", ...)` (`memo_compile_success`, `memo_page_fit`, `memo_overfull_check`, `memo_image_refs_exist`, `memo_image_dimensions`, `memo_placeholder_scan`). Optional `ai_byline:` block (#941, `enabled: false` default) appends disclosure via `render_metadata`.
- **Pre-flight lints**: `memo_image_refs_exist` (`anvil/skills/memo/lib/memo_image_refs.py`, `<!-- anvil-lint-disable: memo_image_refs_exist -->`; errors force `advance: false` under `Memo image refs (lint)`) and `memo_image_dimensions` (`render_gate` check 5, warning-only: >6000 px, >6:1 aspect, >1.5x figsize/dpi mismatch, <25% bbox under `[image_lint]`; `<!-- anvil-lint-disable: memo_image_dimensions -->`).

## `rubric_overrides` details & canary worked examples (#233, #296)

- Recognized inner keys: `memo_subtype` (free string), `dim_N_calibration` (`"calibration applied: <text>"` verbatim suffix), `target_length` (drafter/reviser surface; `target_length_present: bool` in `_summary.md`), plus `unknown_keys` passthrough. `load_rubric_overrides_for_slug` degrades cleanly to empty `RubricOverrides` on absence/malformed BRIEF.
- **`synthesis-brief` (`meridian-synthesis` canary)**: ~11K words across 5 verticals; calibrates dims 1, 5, 6, 7 (`target_length: [9000, 13000]`). See `templates/BRIEF.rubric-overrides.md.example`.
- **`feedback-memo` (`northwind-pitch-strategy` canary)**: ~5K positional feedback memo; calibrates dims 1, 4, 5, 6, 7 (`target_length: [4000, 6000]`).
- **Unstructured Option A fallback**: `BRIEF.md` "Critical reviewer guidance" prose applies inline when structured `rubric_overrides:` is absent; structured config wins when both exist (`commands/memo-review.md` §"Reader dispatch order").
