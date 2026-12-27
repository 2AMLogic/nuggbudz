---
name: report-review
description: Reviewer command for the report skill. Scores the latest report version against the 9-dimension /44 rubric (≥39 advance threshold) and writes a read-only review sibling directory.
---

# report-review — Reviewer

**Role**: reviewer.
**Reads**: `<project>/_project.md`, latest `<project>/<thread>.{N}/` (`report.md` and `exhibits/`).
**Writes**: `<project>/<thread>.{N}.review/` (`verdict.md`, `scoring.md`, `comments.md`, `_summary.md`, `_meta.json`, `_progress.json`; read-only once written). Parallel with `report-audit`.

Reference appendix (load on demand): [references/review-details.md](../references/review-details.md) (`.anvil/skills/report/references/review-details.md`) — Non-Python-driver fallback, rescore-mode details, pre-flight/grounding edge cases, conditional `_summary.md` examples, and rubric-transition templates.

## Inputs

- **Project + thread path**: `<project>/<thread>`.
- **Project context**: `<project>/_project.md` (recipient, engagement_id, voice_notes, confidentiality_class, optional `customer` slug).
- **Customer context** (conditional, issue #429): `<customers_dir>/<slug>/context.yaml` (configurable via `report.customers_dir`; see `customer-context.template.yaml`) via `anvil/skills/report/lib/customer_context.py::load_context` (enforces `topics_to_avoid` / `topics-to-avoid` in step 6; absent `customer:` → byte-identical to pre-#429).
- **Audience class** (conditional, issue #450): `anvil/skills/report/lib/audience_class.py::resolve_audience_class` (`commercial | defense | internal`; `defense` arms the missing-distribution-statement flag in step 6; absent → byte-identical to pre-#450).
- **Optional voice grounding** (conditional, issues #461, #578): `anvil/lib/project_brief/voice.py::resolve_voice_docs(<project_dir>)` per `anvil/lib/snippets/voice_grounding.md` (absent `voice:` → byte-identical to pre-#578).
- **Latest version dir**: highest `N` with `<thread>.{N}/report.md`.
- **Rubric**: `anvil/skills/report/rubric.md` (9 dims, /44, ≥39/44 threshold, critical flags) + optional `.anvil/skills/report/rubric.overrides.md`.
- **Optional `--rescore-mode <rescore-id>` flag** (issue #368): re-routes `staged_sidecar` to `<thread>.{N}.review.rescore-<rescore-id>/`, reads prior rubric from `<thread>.{N}.review/_meta.json` (NOT `<thread>.{N-1}.review/`), and stamps `_meta.json` with `rescore_state: "completed"` + `rescore_id` (byte-identical when unset).
- **Evidence-drift snapshot** (issue #857): `metadata.evidence_snapshot` in `<thread>.{N}/_progress.json` (checked in step 4g).

## Outputs

```
<project>/<thread>.{N}.review/
  verdict.md       Decision + total /44 + critical flags + priorities (+ conditional ## Rubric version transition)
  scoring.md       Per-dimension table: # | Dimension | Weight | Score | Justification
  comments.md      Line-level comments keyed to report.md headings or excerpts
  _summary.md      JSON-in-markdown (`rubric` block + conditional `voice_grounding` / `subject_voice_grounding`)
  _meta.json       { critic, scorecard_kind: "human-verdict", started, finished, model, schema_version, rubric_id, rubric_total, advance_threshold }
  _progress.json   Phase state for the reviewer (phase: review)
```

**Atomicity** (issues #350, #376): write all required files (`verdict.md`, `scoring.md`, `comments.md`, `_summary.md`, `_meta.json`, `_progress.json`) via `anvil/lib/sidecar.py::staged_sidecar` into leading-dot `.<thread>.{N}.review.tmp/`, atomically renamed (`Path.rename`) to `<thread>.{N}.review/`. Optional `_gate.json` lands in staging outside the required manifest.

## Procedure

1. **Discover state**: find highest `N` with `<thread>.{N}/report.md`. Sweep any stale staging dir for this critic/version via `anvil/lib/sidecar.py::cleanup_one_staging(<thread>.{N}.review)` (parallel-safe, issue #376). If `<thread>.{N}.review/` exists, exit early (idempotent).
2. **Resume check**: step 1 already cleared any partial `.<thread>.{N}.review.tmp/`; if a legacy pre-#350 `<thread>.{N}.review/` exists without `verdict.md`, delete and re-review.
3. **Open the staged sidecar**: invoke `anvil/lib/sidecar.py::staged_sidecar(final_dir=<thread>.{N}.review, required_files=["verdict.md", "scoring.md", "comments.md", "_summary.md", "_meta.json", "_progress.json"])`. Write all files into staging (`_progress.json` last). Initialize `_progress.json` (`phases.review.state = in_progress`, `started = <ISO>`, `for_version = N`) and `_meta.json` (`scorecard_kind: human-verdict`, `rubric_id: "anvil-report-v2"`, `rubric_total: 44`, `advance_threshold: 39`). Cache `prior_rubric_id` from `<thread>.{N-1}.review/_meta.json` if present (else `None`).
   - **When `--rescore-mode <rescore-id>` is set (issue #368)**: re-derive `final_dir` to `<thread>.{N}.review.rescore-<rescore-id>`, re-target prior-review lookup to `<thread>.{N}.review/_meta.json` (NOT `<thread>.{N-1}.review/`), and stamp `_meta.json` with `rescore_state: "completed"` + `rescore_id: "<rescore-id>"` without mutating `<thread>.{N}.review/`.
   - **Non-Python-driver ordering (fail-open, issue #645)**: (1) Primary CLI shim: `(uv run --project .anvil )python -m anvil.lib.sidecar stage|commit|cleanup <thread>.{N}.review` (pass `--required verdict.md,scoring.md,comments.md,_summary.md,_meta.json,_progress.json` on `commit`). (2) Last resort when `python`/`uv` is unavailable: `rm -rf .<thread>.{N}.review.tmp/`, `mkdir`, write all files (`_progress.json` last), verify count via `ls -1`, atomic `mv`, and stamp `"atomicity_fallback": "manual-mv"` in `_meta.json` (`references/review-details.md`).
4. **Read inputs**: `<thread>.{N}/report.md`, `exhibits/`, `_project.md`, `rubric.md`, overrides, and stat `report.pdf` (for step 4c). Load conditional `customer_context` (issue #429; missing/malformed `context.yaml` keeps tier ACTIVE as a `major` finding) and `audience_class` (issue #450; `bad-value` → `major`; if `defense`, read `phases.figures.audience_class_resolved` + `audience_boilerplate` from `<thread>.{N}/_progress.json`).
4b. **Run render-gate (pre-flight)**: invoke `anvil/lib/render_gate/` `gate(...)` on `<thread>.{N}/report.pdf` (`source_paths=[report.md]`, `overfull_threshold_pt=5.0`, `engine="pandoc"`, `build_log` path e.g. `.report-build.log` with `--redact-home`). Fail open if `report.pdf` is absent. Write `_gate.json`; on failure, `to_review(...)` emits blocking `CriticalFlag`s (`references/review-details.md`).
4c. **Verify deliverable existence + freshness**: invoke `anvil/skills/report/lib/pdf_freshness.py::check_pdf_freshness(version_dir)` (stat-only `mtime` check — **fails open** on missing `report.pdf`, independent of `render_gate`). If `report.pdf` is missing or older than `report.md`, append a `major` Dim 7 finding to `comments.md` and cap Dim 7 at `2/4` (no critical flag; `references/review-details.md`).
4d. **Load voice grounding docs (conditional, issues #461, #578)**: invoke `anvil/lib/project_brief/voice.py::resolve_voice_docs(<project_dir>)` per `anvil/lib/snippets/voice_grounding.md`. When inactive (no `voice:` block): skip entirely — byte-identical to pre-#578 (no dim 8 suffix, no `_summary.md.voice_grounding` block). When active: read resolved docs, record any declared-but-missing doc as a `major` finding (tier stays ACTIVE), and cache as `voice_docs_resolved` for steps 5, 6, 9.
4e. **Load subject voice grounding (conditional, issue #613)**: invoke `resolve_subject_voice_docs(<project_dir>)` per `voice_grounding.md` §"Subject voice tier" (cadence fidelity only; substance is `report-audit`'s job). When active, load each subject's `corpus` + `voice_doc`, check `metadata.subject_voice_exemplars`, flag missing files `major`, and cache as `subject_voice_docs_resolved`. Inactive when `subjects` is absent/empty (byte-identical to pre-#613).
4f. **Run pending-marker gate (deterministic, unconditional, issue #841)**: invoke `uv run --project .anvil python -m anvil.lib.pending_marker <thread>.{N}/ --write-review --body report.md`. Writes `<thread>.{N}.pending/_review.json` with non-blocking `pending_dependency` flag (`convergence.blocking_critical_flags` filters it out). Never deduct dimension score (no dimension penalty for well-formed `[PENDING <source>]` / `[PENDING: <source>]` markers); cache `outstanding_sources`, `resolved_sources`, and `pass` for step 9 (`verdict.md`). Manual scan fallback when `uv` is unavailable (`references/review-details.md`).
4g. **Check BRIEF/refs evidence drift (advisory-only, issue #857)**: invoke `uv run --project .anvil python -m anvil.lib.evidence_drift check <project>/<thread>/ <thread>.{N}/` (NEVER routed through `CriticalFlag` machinery). Cache `status` and `changed_paths` for step 9 (`NO-SNAPSHOT` / `CLEAN` / missing `uv` → omit note).
5. **Score each dimension** (1–9 per `rubric.md`, /44 total, into `scoring.md` `# | Dimension | Weight | Score | Justification`):
   - **Quoted-evidence requirement (issue #464 / #475)**: each justification MUST embed ≥1 **verbatim quote from `report.md`** in inline `"..."` + location anchor (`("..." — §2.1)`), per `anvil/lib/snippets/rubric.md` §"Dimension scoring guidance" rule 1 (`no instance of <X> found` allowed at full weight; **Elision with `...` / `…` is permitted** within `ELISION_WINDOW_CHARS`).
   - **Dim 7 cap from step 4c**: cap at `2/4` if `report.pdf` is missing or stale.
   - **Rhetorical economy (D9)**: evaluate whether the whole report is load-bearing; preserve plain-language teaching for non-specialist recipients (`anvil/lib/snippets/plain_language.md`).
   - **Dim 8 (Tone & audience calibration) voice-grounding sub-step (issues #461, #578)**: when the cached `voice_docs_resolved` from step 4d is non-empty:
     - Append verbatim suffix `"voice grounding active — dim 8 scored against <resolved values/style_guide paths>; voice deductions must quote corpus exemplars"` to the dim 8 `scoring.md` justification.
     - Quote a corpus exemplar on every voice deduction (counted in `exemplars_quoted`) alongside the offending `report.md` span, and apply the convergence-with-Claude check (*would I, the AI, also write this sentence?*).
     - Inert when not triggered (`voice_docs_resolved` empty → no dim 8 suffix, byte-identical to pre-#578).
     - **Per-subject voice-fidelity sub-pass (conditional, issue #613)**: when `subject_voice_docs_resolved` from step 4e is non-empty, MUST quote the transcript alongside the drifting line for each deduction (with convergence-with-Claude check), count `exemplars_quoted` and `lines_flagged` per subject, and append `"subject voice tier active — <N> subject(s) scored against transcript corpora"`.
5b. **Validate quoted evidence (deterministic, write-time self-check, issue #464 / #475)**: invoke `uv run --project .anvil python -m anvil.lib.evidence_check <thread>.{N}/ --scoring <staging dir>/scoring.md`. Fix any `missing_evidence` or `fabricated_evidence` findings before exiting staging. Advisory self-check only; never alters existing review dirs.
6. **Identify critical flags** (one-paragraph justification in `verdict.md`): recommendation contradicts finding; named third party mischaracterized; legal/compliance statement without disclaimer; scope creep beyond engagement; conditional `topics_to_avoid` breach (`customer_context`, issue #429); conditional `defense`-class missing distribution statement (`audience_class`, issue #450); conditional **Voice anti-stance violation** (step 4d active — quotes violated values-doc passage, no new flag category is introduced); conditional **Misattribution — voice-identity failure** (step 4e active with ≥2 subjects, issue #613 — cannot fire on <2 subjects; quotes line + Subject A + Subject B corpora, additive, keeps `rubric_id: "anvil-report-v2"`, `rubric_total: 44`, `advance_threshold: 39`, and **does NOT change the rubric total**); plus any dealbreaker causing recipient loss of confidence. Step 4f's `pending_dependency` is NOT a blocking flag here.
7. **Compute total**: `advance = (total >= 39) AND (no critical flags)` (excluding `pending_dependency` via `convergence.blocking_critical_flags`). Orchestrator appends `{iteration: <N>, total: <computed-total>, threshold: 39, rubric_id: "anvil-report-v2"}` to `<thread>.{N}/_progress.json.metadata.score_history` (issue #346).
8. **Write line-level comments**: `comments.md` grouped by severity, keyed to `report.md` headings/excerpts.
9. **Write `verdict.md` and `_summary.md`**:
   - `verdict.md`: Total `XX / 44`, `Decision: advance: true|false`, critical flags, dimension summary, top 3 priorities (if `advance: false`), plus conditional **Outstanding dependencies** (step 4f, issue #841) and **Evidence drift (conditional, step 4g / issue #857)** — advisory only: NEVER routed through `CriticalFlag` machinery, does NOT change `advance`, and does NOT gate the `AUDITED` transition (omitted on `NO-SNAPSHOT` / `CLEAN`).
   - `_summary.md` (issue #346): JSON-in-markdown carrying the `rubric` block (`prior_rubric_inferred: "/40-legacy"` when `prior_rubric_id == null` and a prior sibling exists; omit `prior_rubric_id` on iteration 1):

   ```markdown
   # Review summary

   ```json
   {
     "critic": "review",
     "for_version": <N>,
     "rubric": {
       "id": "anvil-report-v2",
       "total": 44,
       "advance_threshold": 39,
       "dimensions": 9,
       "prior_rubric_id": "anvil-report-v1"
     }
   }
   ```
   ```

   When step 4d is active, emit `"voice_grounding"` `{ran: true, docs_loaded: [...], exemplars_quoted: <n>}` (+ `missing` if any); when inactive, **the block is NOT emitted at all** (no `{ran: false}`). When step 4e is active, emit `"subject_voice_grounding"` (`corpus_files_loaded`, `voice_doc_loaded`, `exemplars_quoted`, `lines_flagged`; **NOT emitted at all** when inactive; **emits BOTH blocks** if author + subject tiers coexist) (`references/review-details.md`).
9b. **Emit `## Rubric version transition` in `verdict.md` (issue #346)**: append `## Rubric version transition` when `prior_rubric_id` differs from `"anvil-report-v2"` or a prior sibling lacks `rubric_id` (`/40-legacy`), noting score deltas are not directly comparable (`references/review-details.md`); omit when matching or on iteration 1.
10. **Update `_progress.json` and commit sidecar**: write `phases.review.state = done`, `completed = <ISO>` last in staging, then exit `staged_sidecar` (verifies manifest and atomically renames `.<thread>.{N}.review.tmp/` → `<thread>.{N}.review/`).
11. **Report**: one-line status with path, total `/44`, `advance`, and critical flags.

## Idempotence and resumability

Completed review (`review.state == done` AND parseable `verdict.md`) is never re-run; crashed runs recover via step 1 cleanup and file-existence validation.

## Parallel-with-audit semantics

Disjoint outputs (`.review/` vs `.audit/`) from `report-audit`; neither reads the other.

## Notes for the reviewer agent

Score for the named recipient in `_project.md` against the tight ≥39/44 customer-facing bar, separate style (`comments.md`) from substantive critical flags, verify engagement scope, and defer factual/numeric auditing to `report-audit`.

## `_progress.json` and `_meta.json` snippets (review sibling)

Per `anvil/lib/snippets/progress.md` and `scorecard_kind.md`:

```json
{
  "version": 1,
  "thread": "<slug>",
  "project": "<project-slug>",
  "for_version": <N>,
  "phases": {
    "review": { "state": "done", "started": "<ISO>", "completed": "<ISO>" }
  }
}
```

```json
{
  "critic": "review",
  "role": "report-review.md",
  "started": "<ISO>",
  "finished": "<ISO>",
  "model": "<model-id>",
  "schema_version": 1,
  "scorecard_kind": "human-verdict",
  "rubric_id": "anvil-report-v2",
  "rubric_total": 44,
  "advance_threshold": 39
}
```

## Git sync (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in an installed consumer repo): if `.anvil/config.json` exists and `git.commit_per_phase` is `true`, end this phase: stage only the dirs this phase wrote, commit as `anvil(<skill>/<phase>): <thread>.{N} [<state>]`, push if `git.push` is `true`. Git failures warn and continue — never fail the phase. When the config or knob is absent, skip this step entirely (default off).

This phase's specifics:
- **Ordering**: after the staged-sidecar atomic rename (issue #350) lands `<thread>.{N}.review/`.
- **Staging target**: ONLY `<thread>.{N}.review/`.
- **Commit**: `anvil(report/review): <thread>.{N} [<state>]` (`REVIEWED` or `REVIEWED+AUDITED` per SKILL.md §State machine).
