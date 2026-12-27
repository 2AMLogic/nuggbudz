---
name: proposal-review
description: Reviewer command for the proposal skill. Scores the latest proposal version against the 9-dimension /44 rubric and writes a read-only review sibling directory. Runs in parallel with proposal-audit; both are required to advance.
---

# proposal-review — Reviewer

**Role**: reviewer (`kind: judgment`).
**Reads**: latest `<thread>/<thread>.{N}/` (`proposal.tex` **and its recursively-resolved `\input`/`\include` children** via `anvil/lib/tex_includes.py`, issue #643, including `figures/<name>.tex` per `proposal-figures.md`, plus `figures/`).
**Writes**: `<thread>/<thread>.{N}.review/` (`verdict.md`, `scoring.md`, `comments.md`, `_summary.md`, `_meta.json`, `_progress.json`; read-only once written). Runs in parallel with `proposal-audit`.

Reference appendix (load on demand): [references/review-details.md](../references/review-details.md) (`.anvil/skills/proposal/references/review-details.md`) — Non-Python-driver fallback, rescore-mode details, pre-flight / posture calibration details, and `_summary.md` field contracts.

## Inputs

- **Thread slug** (positional argument).
- **Latest version dir**: highest `N` with `<thread>.{N}/proposal.tex` under `<thread>/`.
- **`customer_kind`**: from brief frontmatter or `<thread>/.anvil.json` (default `external`; reframes dim 7).
- **`cost_basis`** (issue #840): from `<thread>/BRIEF.md` via `anvil/skills/proposal/lib/project_brief.py::load_cost_basis` (default `quoted`; calibrates dim 6).
- **Rubric**: `anvil/skills/proposal/rubric.md` (9 dims, /44, ≥35/44 threshold, critical flags) + optional `.anvil/skills/proposal/rubric.overrides.md`.
- **Optional `--rescore-mode <rescore-id>` flag** (issue #368): re-routes `staged_sidecar` to `<thread>.{N}.review.rescore-<rescore-id>/`, reads prior rubric from `<thread>.{N}.review/_meta.json` (NOT `<thread>.{N-1}.review/`), and stamps `_meta.json` with `rescore_state: "completed"` + `rescore_id` (byte-identical when unset).

## Outputs

```
<thread>.{N}.review/
  verdict.md       Top-level decision + total /44 + critical flags + top revision priorities
  scoring.md       Per-dimension score (0–weight) + 1–3 sentence justification each
  comments.md      Line-level comments keyed to sections/excerpts across proposal.tex + \input/\include children (#643)
  _summary.md      Top-level `rubric`, `recommendation_target_resolved`, and `cost_basis_resolved` blocks
  _meta.json       { critic, scorecard_kind: "human-verdict", started, finished, model, schema_version, rubric_id, rubric_total, advance_threshold }
  _progress.json   Phase state for the reviewer (phase: review)
```

**Atomicity** (issues #350, #376): write all required files (`verdict.md`, `scoring.md`, `comments.md`, `_summary.md`, `_meta.json`, `_progress.json`) via `anvil/lib/sidecar.py::staged_sidecar` into leading-dot `.<thread>.{N}.review.tmp/`, atomically renamed (`Path.rename`) to `<thread>.{N}.review/`. Optional `_gate.json` lands in staging outside the required manifest.

## Procedure

1. **Discover state**: find highest `N` with `<thread>.{N}/proposal.tex` under `<thread>/`. Sweep any stale staging dir for this critic/version via `anvil/lib/sidecar.py::cleanup_one_staging(<thread>.{N}.review)` (parallel-safe, issue #376). If `<thread>.{N}.review/` exists, exit early (idempotent).
2. **Resume check**: step 1 already cleared any partial `.<thread>.{N}.review.tmp/`; if a legacy pre-#350 `<thread>.{N}.review/` exists without `verdict.md`, delete and re-review.
3. **Open the staged sidecar**: invoke `anvil/lib/sidecar.py::staged_sidecar(final_dir=<thread>.{N}.review, required_files=["verdict.md", "scoring.md", "comments.md", "_summary.md", "_meta.json", "_progress.json"])`. Write all outputs inside staging (`_progress.json` last). Initialize `_progress.json` (`phases.review.state = in_progress`, `started = <ISO>`, `for_version = N`) and `_meta.json` (`scorecard_kind: human-verdict`, `rubric_id: "anvil-proposal-v2"`, `rubric_total: 44`, `advance_threshold: 35`). Cache `prior_rubric_id` from `<thread>.{N-1}.review/_meta.json` if present (else `None`).
   - **When `--rescore-mode <rescore-id>` is set (issue #368)**: re-derive `final_dir` to `<thread>.{N}.review.rescore-<rescore-id>`, re-target prior-review lookup to `<thread>.{N}.review/_meta.json` (NOT `<thread>.{N-1}.review/`), and stamp `_meta.json` with `rescore_state: "completed"` + `rescore_id: "<rescore-id>"` without mutating `<thread>.{N}.review/`.
   - **Non-Python-driver ordering (fail-open, issue #645)**: (1) Primary CLI shim: `(uv run --project .anvil )python -m anvil.lib.sidecar stage|commit|cleanup <thread>.{N}.review` (pass `--required verdict.md,scoring.md,comments.md,_summary.md,_meta.json,_progress.json` on `commit`). (2) Last resort when `python`/`uv` is unavailable: `rm -rf .<thread>.{N}.review.tmp/`, `mkdir`, write all files (`_progress.json` last), verify count via `ls -1`, atomic `mv`, and stamp `"atomicity_fallback": "manual-mv"` in `_meta.json` (`references/review-details.md`).
4. **Read inputs**: load `<thread>.{N}/proposal.tex` **and recursively resolve `\input`/`\include` children** via `anvil/lib/tex_includes.py::resolve_tex_inputs(<thread>.{N}/proposal.tex)` (issue #643; covers `figures/<name>.tex` TikZ standalones per `proposal-figures.md`). The reviewable document is `proposal.tex` plus its resolved children (`ResolvedTex.body`, concatenated tree). A single-file thread degrades to just `proposal.tex` (byte-identical to pre-#643). Missing targets in `ResolvedTex.missing` are reviewer signal (`major` finding in `comments.md`). Enumerate `figures/`, read `customer_kind`, load `rubric.md` + overrides.
   - **Source-of-truth materials note (issue #166)**: enumerate `<thread>/refs/` for source-of-truth materials (`SKILL.md` §"Source-of-truth materials") and note their presence in dim 4 — the per-claim refs back-check is **audit-owned** (`proposal-audit` step 7); do NOT duplicate it here.
4b. **Run render-gate (pre-flight)**: invoke `anvil/lib/render_gate/` `compile_and_gate(...)` with `tex_path=<thread>.{N}/proposal.tex`, `engine="xelatex"`, `extra_source_paths`: `ResolvedTex.files` children from step 4 `resolve_tex_inputs` (not `proposal.tex` alone), `page_cap=None`, `overfull_threshold_pt=5.0`. Degrades gracefully on `compile_status="unavailable"`. Write `_gate.json`; on failure, emit blocking `CriticalFlag`s (`references/review-details.md`).
4j. **Load `recommendation_target` (issue #356)**: invoke `anvil/skills/proposal/lib/project_brief.py::load_recommendation_target(<thread_dir>)` (`"undecided"` triggers dim 8 open-decision-framing calibration; `"invest"` / `"pass"` / `"conditional"` / `None` → standard dim 8). Cache `recommendation_target_resolved`.
4k. **Load `cost_basis` (issue #840)**: invoke `anvil/skills/proposal/lib/project_brief.py::load_cost_basis(<thread_dir>)` (`"quoted"` | `"estimated"` | `"none"` | `None`; orthogonal to `customer_kind`). Cache `cost_basis_resolved`.
4l. **Run pending-marker gate (deterministic, unconditional, issue #841)**: invoke `uv run --project .anvil python -m anvil.lib.pending_marker <thread>.{N}/ --write-review --body proposal.tex` (scans `proposal.tex` and its resolved `\input`/`\include` children, issue #1634). Writes `<thread>.{N}.pending/_review.json` with non-blocking `pending_dependency` flag (`convergence.blocking_critical_flags` filters it out). Never deduct dimension score (no dimension penalty for well-formed `[PENDING <source>]` / `[PENDING: <source>]` markers); cache `outstanding_sources`, `resolved_sources`, and `pass` for step 7 (READY gate) and step 9 (`verdict.md`). Manual scan fallback when `uv` is unavailable (`references/review-details.md`).
5. **Score each dimension** (1–9 per `rubric.md`, into `scoring.md` `# | Dimension | Weight | Score | Justification`):
   - **Quoted-evidence requirement (issue #464 / #475)**: each justification MUST embed ≥1 **verbatim quote from `proposal.tex`** (OR any of its `\input`/`\include` children — issue #643) in inline `"..."` + location anchor (`("..." — §2.1)`), per `anvil/lib/snippets/rubric.md` §"Dimension scoring guidance" rule 1 (`no instance of <X> found` allowed at full weight; **Elision with `...` / `…` is permitted** within `ELISION_WINDOW_CHARS`).
   - **Dim 7 (`customer_kind`)**: `external` = client commit reason; `internal` = budget justification vs alternative.
   - **Dim 6 (`cost_basis`, issue #840)**: `"quoted"` or `None` → standard rubric table; `"estimated"` → score estimate-basis consistency per `rubric.md` and append `"cost_basis: estimated — scoring dim 6 on estimate-basis consistency, not vendor sourceability"`; `"none"` → full weight absent stray un-deferred priced claims, append `"cost_basis: none — no hardware BOM / vendor quotes; dim 6 scores full weight absent a stray un-deferred priced claim"`.
   - **Dim 8 (`recommendation_target: undecided`, issue #356)**: when `recommendation_target_resolved == "undecided"`, apply `rubric.md` §"Dim 8 — `recommendation_target: undecided` calibration" (enumerated decisions, stakes, falsifiability; 5/5→0/5 mapped to cap 4) and append `"recommendation_target: undecided — scoring dim 8 on open-decision framing clarity"`. Inert otherwise.
5b. **Validate quoted evidence (deterministic, write-time self-check, issue #464 / #475)**: invoke `uv run --project .anvil python -m anvil.lib.evidence_check <thread>.{N}/ --scoring <staging dir>/scoring.md` (expands `.tex` via `resolve_tex_inputs` against the resolved body so child quotes pass without false `fabricated_evidence` findings). Fix any `missing_evidence` or `fabricated_evidence` findings before exiting staging. Advisory self-check only; never alters existing review dirs.
6. **Identify critical flags** (one-paragraph justifications in `verdict.md`): reviewer owns flag 1 (*misses a stated hard constraint*), shares flag 3 (*not deliverable as resourced*), and flags obvious flag 2/4 issues. Step 4l's `pending_dependency` is NOT a blocking flag here.
7. **Compute total**: `advance = (total >= 35) AND (no critical flags)` (excluding `pending_dependency` via `convergence.blocking_critical_flags`).
   - **Terminal-state gate for READY (issue #841)**: compute `ready = advance AND (step 4l's pending gate passed)`. When `advance == true` while pending markers remain, hold the thread at `REVIEWED` (not `READY`) and list pending sources in `verdict.md`.
   - **Append `score_history` row (issue #346)**: orchestrator appends `{iteration: <N>, total: <computed-total>, threshold: 35, rubric_id: "anvil-proposal-v2"}` to `<thread>.{N}/_progress.json.metadata.score_history`.
8. **Write line-level comments**: `comments.md` grouped by severity (`blocker`/`major`/`minor`/`nit`), keyed to sections/excerpts.
9. **Write `verdict.md`** per `rubric.md`: `Total: XX / 44`, `Decision: advance: true|false`, critical flags, dimension summary, top 3 priorities (if `advance: false`), plus conditional **Outstanding dependencies** (step 4l, issue #841).
9b. **Write `_summary.md` (issues #346, #356, #840)**: JSON-in-markdown with `rubric`, `recommendation_target_resolved`, and `cost_basis_resolved` (`references/review-details.md`):

    ```markdown
    # Review summary

    ```json
    {
      "critic": "review",
      "for_version": <N>,
      "rubric": {
        "id": "anvil-proposal-v2",
        "total": 44,
        "advance_threshold": 35,
        "dimensions": 9,
        "prior_rubric_id": "anvil-proposal-v1",
        "prior_rubric_inferred": null
      },
      "recommendation_target_resolved": {
        "value": "undecided",
        "applied": true
      },
      "cost_basis_resolved": {
        "value": "estimated",
        "applied": true
      }
    }
    ```
    ```

    When `prior_rubric_id` differs from `"anvil-proposal-v2"` or a prior sibling lacks `rubric_id` (`/40-legacy`), append `## Rubric version transition` at the bottom of `comments.md` (or `findings.md`); omit when matching or on iteration 1 (`references/review-details.md`).
10. **Update `_progress.json` and commit sidecar**: write `phases.review.state = done`, `completed = <ISO>` last in staging, then exit `staged_sidecar` (verifies manifest and atomically renames `.<thread>.{N}.review.tmp/` → `<thread>.{N}.review/`).
11. **Report**: one-line status with `<thread>.{N}.review/` path, total `/44`, `advance`, and critical flags.

## Idempotence and resumability

Completed review (`review.state == done` AND parseable `verdict.md`) is never re-run; crashed runs recover via step 1 cleanup and file-existence validation.

## Notes for the reviewer agent

Score subjective design quality, constraint satisfaction, scope completeness, concrete deliverability, and pitch strength; leave BOM arithmetic and spec link-budget auditing to `proposal-audit`, and make every comment actionable.

## `_progress.json` and `_meta.json` snippets (review sibling)

Per `anvil/lib/snippets/progress.md`, `scorecard_kind.md`, and `timestamp.md`:

```json
{
  "version": 1,
  "thread": "<slug>",
  "for_version": <N>,
  "phases": {
    "review": { "state": "done", "started": "<ISO>", "completed": "<ISO>" }
  }
}
```

```json
{
  "critic": "review",
  "role": "proposal-review.md",
  "started": "<ISO>",
  "finished": "<ISO>",
  "model": "<model-id>",
  "schema_version": 1,
  "scorecard_kind": "human-verdict",
  "rubric_id": "anvil-proposal-v2",
  "rubric_total": 44,
  "advance_threshold": 35
}
```

## Git sync (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in an installed consumer repo): if `.anvil/config.json` exists and `git.commit_per_phase` is `true`, end this phase: stage only the dirs this phase wrote, commit as `anvil(<skill>/<phase>): <thread>.{N} [<state>]`, push if `git.push` is `true`. Git failures warn and continue — never fail the phase. When the config or knob is absent, skip this step entirely (default off).

This phase's specifics:
- **Ordering**: after the staged-sidecar atomic rename (issue #350) lands `<thread>.{N}.review/`.
- **Staging target**: ONLY `<thread>.{N}.review/`.
- **Commit**: `anvil(proposal/review): <thread>.{N} [REVIEWED]`.
