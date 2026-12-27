---
name: paper-review
description: Reviewer command for the paper skill. Scores the latest paper version against the 9-dimension /44 rubric and writes a read-only review sibling directory.
---

# paper-review — Reviewer

**Role**: reviewer.
**Reads**: latest `<thread>.{N}/` (`main.tex` **and its recursively-resolved `\input`/`\include` children** via `anvil/lib/tex_includes.py`, issue #643, plus `refs.bib` and `figures/`).
**Writes**: `<thread>.{N}.review/` with `verdict.md`, `scoring.md`, `comments.md`, `findings.md`, `_review.json`, `_summary.md`, `_meta.json`, and `_progress.json` (read-only once written).

Reference appendices (load on demand):
- [references/review-preflights.md](../references/review-preflights.md) (`.anvil/skills/paper/references/review-preflights.md`) — Non-Python-driver sidecar fallback, rescore-mode details, and full pre-flight contracts/fallbacks (steps 4b–4l).
- [references/review-scoring-notes.md](../references/review-scoring-notes.md) (`.anvil/skills/paper/references/review-scoring-notes.md`) — Per-dimension scoring notes (D1–D9), AI-tell & subject-voice rules, buried-lede check, `_summary.md` conditional blocks, and rubric-transition templates.

## Inputs

- **Thread slug** (positional argument).
- **Latest version directory**: highest `N` with `<thread>.{N}/main.tex`.
- **Rubric**: `anvil/skills/paper/rubric.md` (9 dimensions, /44, ≥35/44 threshold, critical flags) + optional `.anvil/skills/paper/rubric.overrides.md` + optional `<thread>/.anvil.json` `venue` advisory overlay (`SKILL.md` § "Venue overlays").
- **Optional `web_search` knob** (issue #424): when `<thread>/BRIEF.md` (or project `BRIEF.md` `documents:`) sets `web_search: true`, the reviewer MAY run 3–5 targeted searches while scoring **D4** for missing prior work. Discovered identifiers land in `comments.md` as `related-work`-tagged leads recommending a `paper-litsearch` re-run (`cite.py::resolve()` stays in `paper-litsearch`; reviewer never writes `.bib`). When absent/`false`, behavior is byte-identical to default.
- **Optional `--rescore-mode <rescore-id>` flag** (issue #368): re-routes `staged_sidecar` to `<thread>.{N}.review.rescore-<rescore-id>/`, reads prior rubric from `<thread>.{N}.review/_meta.json` (NOT `<thread>.{N-1}.review/`), and stamps `_meta.json` with `rescore_state: "completed"` + `rescore_id`. Byte-identical to default when unset.
- **Declared audience** (issue #1322) & **Evidence-drift snapshot** (issue #857): `audience:` from thread/project `BRIEF.md` (used in steps 4i–4j/5), and `metadata.evidence_snapshot` in `<thread>.{N}/_progress.json` (checked in step 4h).

## Outputs

```
<thread>.{N}.review/
  verdict.md             Top-level decision + total /44 + critical flags + top revision priorities
  scoring.md             Per-dimension score (0–weight) + 1–3 sentence justification each
  comments.md        Line-level comments keyed to headings/excerpts across main.tex + \input/\include children (#643)
  findings.md            Cross-section observations + conditional ## Rubric version transition
  _review.json           Canonical critic JSON (anvil/lib/review_schema.py, rubric: "anvil-pub-v2")
  _review.venue.json     (optional) Advisory venue overlay scorecard (never gates convergence)
  _summary.md            JSON-in-markdown scorecard (`rubric` block + conditional provenance/voice blocks)
  _meta.json             { critic, scorecard_kind: "human-verdict", started, finished, model, schema_version, rubric_id, rubric_total, advance_threshold }
  _progress.json         Phase state (phase: review)
  _gate.json             (optional) Render-gate payload (step 4b)
  _artifact_verify.json  (optional) External-artifact verification capture (step 4f, #663)
```

**Canonical co-write & atomicity (issues #350, #376, #1327)**: the prose quadruple and `_review.json` are BOTH canonical (`_meta.json` declares `scorecard_kind: "human-verdict"`, and `verdict.md` `Total`/`Decision` MUST match `_review.json`). Write all required files (`verdict.md`, `scoring.md`, `comments.md`, `findings.md`, `_review.json`, `_summary.md`, `_meta.json`, `_progress.json`) via `anvil/lib/sidecar.py::staged_sidecar` into a leading-dot `.<thread>.{N}.review.tmp/` staging dir, renamed atomically on completion (`Path.rename`) to `<thread>.{N}.review/`. Under orchestrator output-file guards, whitelist writes to `<thread>.{N}.review/` (see `anvil/lib/snippets/critics.md`).

## Procedure

1. **Discover state**: find highest `N` with `<thread>.{N}/main.tex`. Sweep any leftover staging dir from this critic on this version via `anvil/lib/sidecar.py::cleanup_one_staging(<thread>.{N}.review)` (parallel-safe, issue #376; never touches sibling critics). If `<thread>.{N}.review/` exists, exit early (idempotent).
2. **Resume check**: if a legacy pre-#350 `<thread>.{N}.review/` exists without `verdict.md`, delete it and re-review; otherwise step 1 already cleared any partial `.<thread>.{N}.review.tmp/`.
3. **Open the staged sidecar**: invoke `anvil/lib/sidecar.py::staged_sidecar(final_dir=<thread>.{N}.review, required_files=["verdict.md", "scoring.md", "comments.md", "findings.md", "_review.json", "_summary.md", "_meta.json", "_progress.json"])`. Write all outputs inside the yielded staging directory (`_progress.json` last). Inside staging, initialize `_progress.json` (`phases.review.state = in_progress`, `started = <ISO>`) and `_meta.json` (`scorecard_kind: human-verdict`, `rubric_id: "anvil-pub-v2"`, `rubric_total: 44`, `advance_threshold: 35`). Load `<thread>.{N-1}.review/_meta.json` (if present) and cache `rubric_id` as `prior_rubric_id` (or `None` if absent/legacy).
   - **Non-Python-driver ordering (fail-open, issue #645)**: (1) Primary CLI shim: `(uv run --project .anvil )python -m anvil.lib.sidecar stage <thread>.{N}.review`, write all required files into the printed `.tmp` dir, then `commit <thread>.{N}.review --required verdict.md,scoring.md,comments.md,findings.md,_review.json,_summary.md,_meta.json,_progress.json` (and `cleanup` for step 1). (2) Last resort when `python`/`uv` is unavailable: `rm -rf .<thread>.{N}.review.tmp/`, `mkdir` staging, write all files (`_progress.json` last), verify count via `ls -1`, atomic `mv` to final dir, and stamp `"atomicity_fallback": "manual-mv"` in `_meta.json`. See `references/review-preflights.md`.
   - **When `--rescore-mode <rescore-id>` is set (issue #368)**: re-derive `final_dir` to `<thread>.{N}.review.rescore-<rescore-id>`, re-target prior-review lookup to `<thread>.{N}.review/_meta.json` (NOT `<thread>.{N-1}.review/`), and stamp `_meta.json` with `rescore_state: "completed"` and `rescore_id: "<rescore-id>"` without mutating `<thread>.{N}.review/`.
4. **Read inputs**: load `<thread>.{N}/main.tex` **and recursively resolve `\input`/`\include` children** via `anvil/lib/tex_includes.py::resolve_tex_inputs(<thread>.{N}/main.tex)` (issue #643). The reviewable document is `main.tex` plus its resolved children (`ResolvedTex.body`, concatenated tree). A single-file thread degrades to just `main.tex` (byte-identical to pre-#643). Missing targets in `ResolvedTex.missing` are reviewer signal (`major` finding in `comments.md`). Load `refs.bib`, `figures/`, `rubric.md`, any `.anvil/skills/paper/rubric.overrides.md`, and call `anvil.lib.rubric.discover_venue_rubric(<thread>, <skill_root>)` (warn on stdout and continue if declared `venue` has no matching YAML).
4b. **Run render-gate (pre-flight)**: invoke `anvil/lib/render_gate/` `gate(...)` with `pdf_path=<thread>.{N}/main.pdf`, `log_path=<thread>.{N}.audit/compile-log.txt`, `source_paths`: `ResolvedTex.files` (from step 4 `resolve_tex_inputs`, not `[main.tex]` alone), `page_cap=None`, `overfull_threshold_pt=5.0`. If `main.pdf` / `compile-log.txt` are absent, fail open with stdout notice and continue. Write `GateResult.to_json()` to `_gate.json`; on `passed=False`, append `render_gate_<dim>` critical flags via `GateResult.to_review(...).critical_flags`. See `references/review-preflights.md`.
4c. **Run numeric-consistency pre-scoring check (advisory, warn-only, issue #462/#1399)**: invoke `uv run --project .anvil python -m anvil.lib.numeric_consistency <thread>.{N}/ --write-review` (`--body <path>` if non-standard entry). Checks the step 4 document — `main.tex` with each `\input`/`\include` child expanded in reading order (issue #1634) — so values in different section files are compared and a finding in a child cites it (`sections/<name>.tex:L<n>`). Writes `<thread>.{N}.numeric/_review.json` (advisory warnings only, no critical flag). Confirm `quoted_variant` / `unbridged_headline_pair` hits and fold real findings into `comments.md` and step 6 judgment. Fail-open manual fallback when `uv` is unavailable: perform manual claim-vs-claim check and log fallback in `comments.md` (`references/review-preflights.md`).
4d. **Provenance back-check (conditional, issue #612)**: invoke `anvil/lib/project_brief/voice.py::resolve_corpus_dirs(<project_dir>)` per `anvil/lib/snippets/provenance.md`. When active, verify `metadata.corpus_dirs_resolved`, spot-sample 5–10 rows from `<thread>.{N}/provenance.md`, and emit `kind: judgment` findings quoting both claim and passage (unresolvable/missing map/missing dir → `major`; unsupported claim → `blocker`; stale line range with intact `Anchor` → note for `paper-audit`). When `corpus:` is absent/null/empty: byte-identical no-op.
4e. **Load subject voice grounding (conditional, issue #613)**: invoke `resolve_subject_voice_docs(<project_dir>)` per `anvil/lib/snippets/voice_grounding.md`. When active, load each subject's `corpus` + `voice_doc`, verify `metadata.subject_voice_exemplars`, flag missing files as `major`, and cache for steps 5/6/10. Inactive when `subjects` is absent/empty.
4f. **Run external-artifact verification gate (conditional, issue #663)**: call `anvil/skills/paper/lib/artifact_verify.py::discover_artifact_verify(<thread>)`. When absent: no-op. When declared: run all commands via `verify(...)`, write `_artifact_verify.json`, and emit `artifact_verify_<n>` critical flags on failure (unresolvable `cwd`/executable → fail-open warning + `major` finding).
4g. **Run pending-marker gate (deterministic, unconditional, issue #842)**: invoke `uv run --project .anvil python -m anvil.lib.pending_marker <thread>.{N}/ --write-review` (`--body <path>` override supported). Scans `main.tex` and every resolved `\input`/`\include` child (issue #1634); a marker in a child is cited as `sections/<name>.tex:L<n>`. Writes `<thread>.{N}.pending/_review.json` with non-blocking `pending_dependency` flag when `[PENDING <source>]` / `[PENDING: <source>]` markers remain. Never deduct dimension scores for well-formed markers; cache `outstanding_sources`, `resolved_sources`, and `pass` for steps 7 and 9. Manual scan fallback when `uv` is unavailable (`references/review-preflights.md`).
4h. **Check BRIEF/refs evidence drift (advisory-only, issue #857)**: invoke `uv run --project .anvil python -m anvil.lib.evidence_drift check <thread>/ <thread>.{N}/` (NEVER routed through `CriticalFlag` machinery). Cache `status` and `changed_paths` for `verdict.md` step 9 (`NO-SNAPSHOT` / `CLEAN` / missing `uv` → omit note).
4i. **Run audience-fit pre-flight (advisory-only, issue #1322)**: invoke `uv run --project .anvil python -m anvil.lib.audience_check <thread>.{N}/ --write-review`. Writes `<thread>.{N}.audience/_review.json` (`kind: tool_evidence`, `critic_id: "audience"`, `score=None`, no critical flags) for `governance_vocabulary`, `private_locator`, and `unlinked_artifact_path`. Confirm hits against declared audience before deducting in step 5; manual read fallback if `uv` is unavailable (`references/review-preflights.md`).
4j. **Run the reader-flow lens (fresh-context subagent, advisory) — issue #1397**: dispatch a **fresh-context** subagent (`Task`/`Agent` tool in Claude Code, or `invoke_subagent(TypeName="self", Role="Paper Reader-Flow Critic", Prompt=...)` in Antigravity with reactive wakeup — end your turn to await the subagent message rather than polling) that has **no access to this scoring pass**. Pass only (a) **both** paper inputs when both exist: `<thread>.{N}/main.pdf` and the `main.tex` `\input` tree (resolved via `anvil/lib/tex_includes.py`), falling back to whichever exists, and (b) the declared audience (see **No declared audience** below if omitted). Instruct it to read **source-led (#1437)**: first read the `\input` tree front to back once for classes 1, 2, 3, 5, 6, 7; only then consult the PDF solely to judge page placement (classes 4 and 9). Do NOT pass it `scoring.md`, step 4c-4i findings, or any prior review. Brief it with exactly the text of [references/readerflow-brief.md](../references/readerflow-brief.md) (`.anvil/skills/paper/references/readerflow-brief.md`): read that file and pass its contents verbatim and in full (the role, the class 1–7 and 9 definitions, the finding format, the glossary table and the glossary/findings agreement rule). Do not summarize, shorten, reorder or re-word it, and do not substitute `rubric.md`'s class list, which is the scoring pass's document. The brief is the measured instrument (issue #1632): the #1396 acceptance evidence describes this text and its wording was tuned against recall (#1418, #1432, #1437), so a paraphrase is a different, unmeasured lens.
    - Write `<thread>.{N}.readerflow/` via `staged_sidecar` (`_review.json`, `glossary.md`, `_meta.json` last): `kind: "judgment"`, `critic_id: "readerflow"`, all `score: null`, `dimension: "7"`, no critical flags.
    - **Recurrence measure (post-lens, scoring pass only) — issue #1419**: if `<thread>.{N-1}.readerflow/_review.json` exists, run `anvil/skills/paper/lib/readerflow_recurrence.py::recurrence(prior_findings, current_findings)` (never passed to the subagent) and record `recurrence` in `.readerflow/_meta.json` and `comments.md`.
    - **Class 8 (caveat widening)**: if `paper-revise` supplied a reworded-caveats list, check each changed quantifier/causal connective/scope phrase against underlying evidence and record drifts as `major` `class 8` findings in `.readerflow/`.
    - **No declared audience**: when neither the thread nor project `BRIEF.md` declares an audience, brief the subagent with `"an intelligent reader from an adjacent field, not a specialist in this paper's subfield"` and note `"audience": "default-adjacent-field"` in `_meta.json` and `comments.md`.
    - **Tooling-absent / no-PDF ordering (fail-open, manual fallback)**: when no subagent can run or neither PDF nor `main.tex` exists, emit notice, perform a manual front-to-back read for classes 1–7 and 9, fold hits into `comments.md` / dim 7, skip `.readerflow/`, and note the fallback in `comments.md` (`references/review-preflights.md`).
    - Advisory only: confirm lens findings in step 5 before deducting in dim 7.
4k. **Run reader-flow lint (advisory-only, issue #1401)**: invoke `uv run --project .anvil python -m anvil.lib.reader_flow_lint <thread>.{N}/ --write-review` (`define_before_use`, `variant_pair`, `roadmap_order` → `<thread>.{N}.readerflowlint/_review.json`, `minor`, no critical flag; manual fallback if `uv` is unavailable).
4l. **Run float-proximity pre-flight (advisory-only, issue #1398)**: invoke `uv run --project .anvil python -m anvil.lib.float_proximity <thread>.{N}/ --write-review` (`<thread>.{N}.floats/_review.json`, `minor`, no critical flag; fail-open if `.aux`, `.pdf`, `pdftotext`, or `uv` is missing).
5. **Score each dimension** (1–9 per `rubric.md`, loading `references/review-scoring-notes.md` for detailed D1–D9 calibration, AI-tell check, subject voice sub-pass, underclaiming/buried-lede cold-reader check, reader-flow cap, and audience-fit deductions):
   - **D4** (Web search & related work, #424); **D7 — Prose & structural quality (D7)** (apply **Audience fit (D7 / D9) — issue #1322** from step 4i; apply **default AI-tell check** banning **self-flattering** / **structural-importance announcement** fluff — does not require a hand-authored `voice.md`; when step 4e's subject voice tier is active, append `"subject voice tier active — <N> subject(s) scored against transcript corpora, subject-voice deductions must quote transcripts"`, MUST quote the transcript alongside convergence-with-Claude); **D9** (mirror the D9 economy failure check with the semantic-work exception + structural-importance announcement filter, plus reader-flow cap & underclaiming/buried-lede cold-reader check — `references/review-scoring-notes.md`).
   - **Quoted-evidence requirement (issue #464 / #475)**: each dimension's justification MUST embed at least one **verbatim quote from the resolved body** (`main.tex` OR any of its `\input`/`\include` children — issue #643) in inline `"..."` followed by a location anchor (`"..." — §2.1`), per `anvil/lib/snippets/rubric.md` §"Dimension scoring guidance" rule 1. A dim scored at full weight MAY substitute `no instance of <X> found`. **Elision with `...` / `…` is permitted** within `ELISION_WINDOW_CHARS` (`--`/`---` folded symmetrically).
   - Record the table in `scoring.md` with columns `# | Dimension | Weight | Score | Justification`.
5b. **Validate quoted evidence (deterministic, write-time self-check, issue #464 / #475)**:
   - After writing `scoring.md` in staging, invoke `uv run --project .anvil python -m anvil.lib.evidence_check <thread>.{N}/ --scoring <staging dir>/scoring.md` (`--body <path>` for non-standard entry points). It expands `.tex` via `resolve_tex_inputs` against the resolved body so child-section quotes pass without false `fabricated_evidence` findings.
   - Fix any `missing_evidence` (add verbatim quote + anchor or full-weight absence marker) or `fabricated_evidence` (re-read resolved body, re-quote verbatim, and re-check score) before exiting the staging block. Advisory boundary: governs this review's staging output only. Manual span-verification fallback when `uv` is unavailable (`references/review-scoring-notes.md`).
6. **Identify critical flags**: evaluate against `rubric.md` examples and any dealbreaker a sophisticated reader would catch; write one-paragraph justifications in `verdict.md`.
   - **Fabrication-class flags (conditional, issue #612)**: when step 4d's corpus tier is active and back-check caught fabrication, raise additive flags from `provenance.md` §Section 6 (`fabricated_quote`, `fabricated_fact`, `misattribution_of_substance`, `anachronism`, `unattributed_paraphrase`) quoting artifact text and corpus evidence. Keeps `rubric_total: 44`, `advance_threshold: 35`.
   - **Misattribution — voice-identity failure (conditional, issue #613)**: when step 4e has ≥2 subjects and a line attributed to Subject A matches Subject B and contradicts Subject A, raise additive flag quoting line + both corpora (cannot fire on <2 subjects; keeps `rubric_id: "anvil-pub-v2"`, `rubric_total: 44`, `advance_threshold: 35`, and **does NOT change the rubric total**).
   - **Unresolved pending marker (issue #842)**: step 4g's `pending_dependency` flag is non-blocking; surface as an outstanding dependency (step 9), never as an ordinary blocking flag.
   - **Audience-fit findings (issue #1322)**: not critical flags by default unless the defect independently disqualifies the paper for its venue.
7. **Compute total**: sum dimension scores. `advance = (total >= 35) AND (no blocking critical flags)` (using `convergence.blocking_critical_flags` so `pending_dependency` never forces `advance: false`).
   - **Terminal-state gate for READY (issue #842)**: `ready = advance AND (step 4g pending gate passed)`. If `advance == true` while pending markers remain, hold at `REVISED` (not `READY`) and list pending sources in `verdict.md`.
   - **Append `score_history` row (issue #346)**: orchestrator appends `{iteration: <N>, total: <computed-total>, threshold: 35, rubric_id: "anvil-pub-v2"}` to `<thread>.{N}/_progress.json.metadata.score_history`.
8. **Write line-level comments**: in `comments.md`, group actionable feedback by severity (`blocker` / `major` / `minor` / `nit`) keyed to headings/excerpts across `main.tex` and resolved children; tag related-work items (`related-work`), including any `web_search: true` leads recommending `paper-litsearch`.
9. **Write `verdict.md`** per `rubric.md`: `Total: XX / 44`, `Decision: advance: true|false`, critical flags, dimension summary table, top 3 revision priorities (if `advance: false`), plus conditional **Outstanding dependencies** (step 4g, issue #842) and **Evidence drift (conditional, step 4h / issue #857)** — advisory only: NEVER routed through `CriticalFlag` machinery, does NOT change `advance`, and does NOT gate the terminal transition (omitted on `NO-SNAPSHOT` / `CLEAN`).
10. **Write canonical `_review.json` and `_summary.md`**:
    - `_review.json` (`anvil/lib/review_schema.py`): `version_dir: "<thread>.{N}"`, `critic_id: "paper-review"`, `rubric: "anvil-pub-v2"`, `scores` (dims 1–9 with `max`), `findings`, `critical_flags`, `total`, `threshold: 35`, `verdict`. Drives the convergence gate.
    - `_summary.md` (issue #346): JSON-in-markdown carrying the `rubric` block (`prior_rubric_inferred: "/40-legacy"` when `prior_rubric_id == null` and a prior sibling exists; omit `prior_rubric_id` on iteration 1):

    ```markdown
    # Review summary

    ```json
    {
      "critic": "review",
      "for_version": <N>,
      "rubric": {
        "id": "anvil-pub-v2",
        "total": 44,
        "advance_threshold": 35,
        "dimensions": 9,
        "prior_rubric_id": "anvil-pub-v1"
      }
    }
    ```
    ```

    When active, also emit `provenance_back_check` (step 4d, issue #612 — omitted when inactive per the no-`ran:false` convention) and `subject_voice_grounding` (step 4e, issue #613 — `{ran: true, subjects: { "<name>": { "corpus_files_loaded": [...], "voice_doc_loaded": ..., "exemplars_quoted": <n>, "lines_flagged": <n> } } }`; **NOT emitted at all** / no `{ran: false}` entry when inactive) (`references/review-scoring-notes.md`).
10b. **Emit `## Rubric version transition` in `findings.md` (issue #346)**: when `prior_rubric_id` differs from `"anvil-pub-v2"` or a prior sibling lacks `rubric_id` (`/40-legacy`), write `## Rubric version transition` noting that the score delta is not directly comparable (`references/review-scoring-notes.md`); omit when `rubric_id` matches or on iteration 1.
11. **Venue overlay (conditional)**: if `discover_venue_rubric` returned a `Rubric` in step 4, score venue dimensions and write advisory `_review.venue.json` (`critic_id: "paper-review-venue"`, never gates convergence); summarize in `verdict.md`.
12. **Update `_progress.json` and commit sidecar**: write `phases.review.state = done`, `completed = <ISO>` last inside staging, then exit `staged_sidecar` (verifies manifest and atomically renames `.<thread>.{N}.review.tmp/` → `<thread>.{N}.review/`).
13. **Report**: print `<thread>.{N}.review/` path and one-line summary (`Reviewed <thread>.{N} → <thread>.{N}.review/ (XX/44, advance: ..., N critical flags)`).

## Idempotence and resumability

- Completed review (`review.state == done` AND `verdict.md` exists with parseable score) is never overwritten.
- Crashed review is re-runnable after clearing partial staging output (validated by file existence, not flag alone).

## Notes for the reviewer agent

- **Be honest, not encouraging.** Score as a sophisticated program committee member at the target venue; boring/cautious papers that bury their organizing idea fail the underclaiming check (step 5).
- **Distinguish assertion from evidence**, make every comment actionable, and defer per-citation claim-support verification to `paper-audit`.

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
  "role": "paper-review.md",
  "started": "<ISO>",
  "finished": "<ISO>",
  "model": "<model-id>",
  "schema_version": 1,
  "scorecard_kind": "human-verdict",
  "rubric_id": "anvil-pub-v2",
  "rubric_total": 44,
  "advance_threshold": 35
}
```

## Git sync (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in an installed consumer repo): if `.anvil/config.json` exists and `git.commit_per_phase` is `true`, end this phase: stage only the dirs this phase wrote, commit as `anvil(<skill>/<phase>): <thread>.{N} [<state>]`, push if `git.push` is `true`. Git failures warn and continue — never fail the phase. When the config or knob is absent, skip this step entirely (default off).

This phase's specifics:
- **Ordering**: after the staged-sidecar atomic rename (issue #350) lands `<thread>.{N}.review/`.
- **Staging target**: ONLY this command's own `<thread>.{N}.review/` sidecar.
- **Commit**: `anvil(paper/review): <thread>.{N} [REVIEWED]`.
