---
name: essay-review
description: Reviewer for the essay skill. Runs the deterministic pre-flight gates (numeric consistency BLOCKING, hyperlink resolution BLOCKING, rhetoric lint advisory), the coherence/register LLM passes, and scores the 9-dimension /44 anvil-essay-v1 rubric (≥35 advance) with corpus-grounded voice fidelity as owned dim 2. DRAFTED/REVISED → REVIEWED transition.
---

# essay-review — Reviewer

**Role**: reviewer (single content critic + deterministic gate runner).
**Reads**: latest `<thread>.{N}/<thread>.md` (+ `provenance.md` when claim ledger has ≥1 row — issue #1198), project `BRIEF.md` (+ resolved `voice:` docs), `<thread>/refs/` + shared `research/`, `rubric.md`, consumer `.anvil/skills/essay/rubric.overrides.md`, prior `<thread>.{M}.review/` siblings (M < N).
**Writes**: `<thread>.{N}.review/` (`verdict.md`, `scoring.md`, `comments.md`, `_summary.md`, `_gate.json`, `_meta.json`, `_progress.json`) plus `<thread>.{N}.numeric/` and `<thread>.{N}.hyperlinks/` sidecars (read-only once written).

Reference appendix (load on demand): [references/review-details.md](../references/review-details.md) (`.anvil/skills/essay/references/review-details.md`) — migrated-corpus `.bak` recovery rationale, rhetoric-rules resolution, self-exclusion / claim-ledger details, downstream-risk example, and conditional `_summary.md` schemas.

## Outputs

```
<thread>.{N}.review/
  verdict.md       Advance / block + total /44 + critical-flag paragraphs + top revision priorities
  scoring.md       Per-dimension table: # | Dimension | Weight | Score | Justification
  comments.md      Line-level comments (severity + scope), optional `Downstream risk:` line (step 6c)
  _summary.md      Rubric block, gates echo, scope_distribution, conditional voice/provenance/ledger blocks
  _gate.json       Deterministic pre-flight record (step 3)
  _meta.json       { critic, role, started, finished, model, schema_version, scorecard_kind: "human-verdict",
                     rubric_id: "anvil-essay-v1", rubric_total: 44, advance_threshold: 35 }
  _progress.json   Phase state for the reviewer
```

**Atomicity** (issues #350, #376, #881): written atomically via `anvil/lib/sidecar.py` into leading-dot `.<thread>.{N}.review.tmp/` and renamed atomically on completion; entry sweeps run `cleanup_one_staging` (`.tmp`) and `recover_interrupted_replace` (`.bak`) unconditionally.

## Procedure

1. **Discover state, sweep, open sidecar**: find highest `N` with `<thread>.{N}/<thread>.md`. Run `cleanup_one_staging(<thread>.{N}.review)`, **then `recover_interrupted_replace(<thread>.{N}.review)`** unconditionally before checking idempotency (issue #881 — markdown-driven sessions with no Python driver can die cross-session mid-replace leaving a `.bak` sibling).
   - **Content-aware idempotency check** (`anvil/lib/critics.py::_has_recognizable_review()`):
     - **Dir does not exist** → open `staged_sidecar(final_dir=<thread>.{N}.review, required_files=["verdict.md", "scoring.md", "comments.md", "_summary.md", "_gate.json", "_meta.json", "_progress.json"])`.
     - **Dir exists AND is recognizable** → exit early (idempotent).
     - **Dir exists but is NOT recognizable** (migrated-corpus foreign content such as `project-migrate` `review.md`, issue #881 — **not bare** existence check) → use `stage_replace(<thread>.{N}.review)` (seeds staging with preserved files like `review.md`), write all required files alongside preserved files, then `commit_replace(<thread>.{N}.review, required_files=["review.md", "verdict.md", "scoring.md", "comments.md", "_summary.md", "_gate.json", "_meta.json", "_progress.json"])` (or `abort_replace` on caught failure). Legacy `review.md` stays at `<thread>.{N}.review/review.md` for `anvil:rubric-rebackport` / `project-migrate --adopt-review` (`adopt_review.py`).
   - Initialize `_progress.json` and `_meta.json` (`scorecard_kind: "human-verdict"`, `rubric_id: "anvil-essay-v1"`, `rubric_total: 44`, `advance_threshold: 35`; cache `prior_rubric_id` from `<thread>.{N-1}.review/_meta.json` if present).
   - **Non-Python-driver ordering (fail-open, issue #645)**:
     1. **Primary — `python -m anvil.lib.sidecar` CLI shim** (prefix `uv run --project .anvil` in installed repos): run `sidecar cleanup <thread>.{N}.review` and `sidecar recover-replace <thread>.{N}.review`; then `sidecar stage` → write files → `sidecar commit` (or for migrated corpus: `sidecar replace` → write files → `sidecar commit-replace --required review.md,...`, with `sidecar abort-replace` on caught error).
     2. **Last resort — manual `mv`-based staging**: sweep `.tmp`, `mkdir .<thread>.{N}.review.tmp/`, write all files (`_progress.json` last), verify file count via `ls -1`, `mv` atomically to `<thread>.{N}.review/`, and stamp `"atomicity_fallback": "manual-mv"` in `_meta.json` (`references/review-details.md`).
2. **Read inputs**: `<thread>.md`, matching BRIEF `documents:` entry (`target_length`, default 500–1500 words via `python -m anvil.lib.word_count <body>`), `rubric.md`, overrides, `<thread>.{N}/_progress.json`, prior reviews.
3. **Run deterministic pre-flight gates (BEFORE judgment)** and write `_gate.json`:
   - **3a. Numeric consistency — BLOCKING**: `uv run --project .anvil python -m anvil.lib.numeric_consistency <thread>.{N}/ --write-review --blocking` (writes `.numeric/_review.json`, raises `CriticalFlag` → `Verdict.BLOCK`; mirror in `verdict.md` flag 7; honors `<!-- anvil-lint-disable: numeric_consistency -->`).
   - **3b. Hyperlink resolution — BLOCKING for broken/unresolvable links**: `python -m anvil.lib.hyperlink_resolver <thread>.{N}/ --write-review` (optional `--check-external` only when asked; writes `.hyperlinks/_review.json`; cross-thread failures emit `critical_broken_cross_thread_anchor` via aggregator, broken internal/wiki links escalate in step 8).
   - **3c. Rhetoric lint — ADVISORY** (issue #463): resolve `anvil.lib.project_brief.resolve_rhetoric_rules(<project_dir>)` (`extra_rules_path=` omitted — omit the `extra_rules_path=` kwarg — when `None`; pass `extra_rules_path=entry.paths[0]` when resolved; when `missing == True`, **still pass the path** and Do NOT silently omit the kwarg) to `anvil/lib/rhetoric_lint.py::lint_rhetoric`. Warning-ceiling only: **do NOT escalate severities** or gate (`references/review-details.md`).
   - **Write `_gate.json`**: `{ "numeric": {"ran": true, "blocking": true, "pass": <bool>, "findings": <count>, "critical_clusters": <count>}, "hyperlinks": {"ran": true, "pass": <bool>, "broken_internal": <count>, "broken_cross_thread": <count>, "external_probed": <bool>}, "rhetoric": {"ran": true, "advisory": true, "warnings": <count>, "infos": <count>} }`.
4. **Load voice grounding (conditional — issues #461, #890)**: invoke `anvil/lib/project_brief/voice.py::resolve_voice_docs(<project_dir>, exclude_self_slug=<thread>)` per `anvil/lib/snippets/voice_grounding.md` (**Self-published exclusion**: `excluded` entries and `exclusion_reasons` are surfaced; **Thin-corpus guard**: flag `corpus_thin` when `< 2` exemplars remain). Verify `metadata.voice_exemplars`, flag missing files `major`, and cache for steps 6/7/9. When inactive (no `voice:` block), emit a **`major` finding recommending the operator declare** `voice:` in `BRIEF.md` (this is **not a crash**) and score dim 2 uncalibrated.
4b. **Load subject voice grounding (conditional — issue #598)**: invoke `resolve_subject_voice_docs(<project_dir>)` per `voice_grounding.md` §"Subject voice tier". Flag declared-but-missing files `major`; cache for dim 2, flag 8, and `_summary.md`. Inactive when `subjects` is absent/empty.
4c. **Provenance back-check (conditional — issue #611)**: invoke `resolve_corpus_dirs(<project_dir>)` per `anvil/lib/snippets/provenance.md`. When active, verify `metadata.corpus_dirs_resolved`, run `python -m anvil.lib.provenance_anchor check <thread>.{N}/provenance.md <corpus_root> [...]` over the whole table, then spot-sample 5–10 rows (prioritized by step 4d) emitting `kind: judgment` findings quoting claim and cited passage (unresolvable/missing map/missing dir → `major`; unsupported claim → `blocker`). When `corpus:` is absent/null/empty: byte-identical no-op (unless step 4d runs on `derived` rows).
4d. **Claim ledger — prioritized batching (conditional — issue #1198)**: when `<thread>.{N}/provenance.md` has ≥1 row, run `python -m anvil.lib.claim_ledger`? No — `python -m anvil.skills.essay.lib.claim_ledger check <thread>.{N}/provenance.md <corpus_root> [...]`. Check every `NEVER_VERIFIED` / `NEEDS_REVERIFY` row in this same pass (`Kind: corpus` via 4c, `Kind: derived` via `refs/`/`research/`), never modify `<thread>.{N}/provenance.md`, and record clean line numbers in `_summary.md.claim_ledger.checked_clean_lines` + `claim_ledger::summarize` (`metadata.claim_ledger_summary`).
5. **LLM coherence passes (before scoring)**:
   - **5a. Dinner-party register lens**: sharing at dinner vs winning an argument; quote 1–2 lines; feeds dim 6.
   - **5b. Example-coherence pass (BLOCKING via flag 6)**: restate central claim and central worked example; verify the example physically needs what the claim states (check physics/units/closing images); quote both on failure.
   - **5c. Full claim-vs-claim numeric pass**: audit every number, arithmetic claim, unbridged population reference, and spelled-out/cross-section discrepancy; raise flag 7 with arithmetic on real failures.
   - **5d. Link-coverage judgment (`major`, never critical)**: dinner-party-in-reverse test for named entities (`comments.md` → dim 7).
   - **5e. Thesis-unity check** — `5e. Thesis-unity check` (issue #1148 — `major`, never critical): restate the essay's single argument in one sentence and flag any `##`-level section whose deletion would not weaken the argument (`scope: reduce`, zero exemption — **craft-preservation rule, not a relevance exemption**: MUST run — and MAY raise a `major` finding — on a section already listed as "What's working."). **Zero or one** `##` sections **passes vacuously** — **do NOT force a vacuous finding**.
6. **Score the 9 dimensions** per `rubric.md` into `scoring.md` (`# | Dimension | Weight | Score | Justification`):
   - **Quoted-evidence requirement (issue #464 / #475)**: each justification MUST embed ≥1 **verbatim quote from `<thread>.md`** in inline `"..."` + location anchor (`("..." — §2.1)`), per `anvil/lib/snippets/rubric.md` §"Dimension scoring guidance" rule 1 (`no instance of <X> found` allowed at full weight; **Elision with `...` / `…` is permitted** within `ELISION_WINDOW_CHARS`).
   - **Dim 2 (Voice fidelity — owned)**: apply convergence-with-Claude check, quote corpus exemplars on every voice deduction, and append triggered calibration/self-exclusion/thin-corpus suffixes (`references/review-details.md`). Run per-subject sub-pass if step 4b is active (quoting transcript + drifting line).
   - **Dim 9 (Rhetorical economy)**: cite anti-patterns + advisory 3c hits, preserve plain-language teaching (`plain_language.md`), and echo every dim 9 instance as `scope: reduce` in `comments.md`.
   - Dim 6 consumes 5a; **dim 7 consumes 5d plus 5e** plus argument-chain judgment.
6b. **Validate quoted evidence (deterministic, write-time self-check, issue #464 / #475)**: run `uv run --project .anvil python -m anvil.lib.evidence_check <thread>.{N}/ --scoring <staging dir>/scoring.md`. Fix any `missing_evidence` or `fabricated_evidence` findings before exiting staging (corpus-exemplar quotes in dim 2 are tolerated so long as ≥1 essay quote matches). Advisory self-check only; never alters existing review dirs.
6c. **Annotate downstream-risk findings (issue #1197)**: when applying a `comments.md` entry's fix foreseeably breaks something else, append `Downstream risk:` (`cross-reference-dangle`, `envelope-breach`, or prose consequence) under `Comment:`. Never add boilerplate to routine fixes (`references/review-details.md`).
7. **Identify critical flags** (one-paragraph justifications in `verdict.md`): 7 base flags (`anti-stance` + `out-of-standing`, `generic AI cadence`, `factual error`, `unattributed borrowing`, `example coherence` 5b, `numeric consistency` 3a+5c), plus conditionally:
   - **Flag 8 — Misattribution (voice-identity, issue #598)**: ≥2 subjects declared and Subject A line matches Subject B while contradicting Subject A (voice-identity only, not substance).
   - **Flags 9–13 — Fabrication-class (issue #611)**: active corpus tier + clear fabrication (`fabricated_quote`, `fabricated_fact`, `misattribution_of_substance`, `anachronism`, `unattributed_paraphrase` per `provenance.md` §Section 6). Additive; keeps `rubric_total: 44` / `advance_threshold: 35`.
8. **Verdict** into `verdict.md`: total /44, critical-flag count, `advance: true` iff total ≥35 AND zero unresolved critical flags AND blocking gates pass (3a clean; 3b no broken internal/cross-thread links). Include top 3 revision priorities (at least one `scope: reduce` if dim 9 < 4/5) and "What's working".
9. **Write `_summary.md`**: `rubric` block (`anvil-essay-v1`, 44, 35, 9, optional `prior_rubric_id`), per-dim scores, gates echo, `scope_distribution`, plus conditional blocks only when active (no-`ran:false` convention — omitted when inactive): `voice_grounding` (with `corpus_excluded` / `voice_corpus_exclude` / `corpus_thin` when triggered), `subject_voice_grounding`, `provenance_back_check`, and `claim_ledger` (`references/review-details.md`).
10. **Finalize `_meta.json` + `_progress.json`** (`_progress.json` last) inside staging, then exit `staged_sidecar` / `commit_replace` (atomic rename to `<thread>.{N}.review/`).
11. **Report**: one-line status with total, critical flags, gate summary, and next command (`essay-revise <thread>`).

## What essay-review does NOT do

- Never edits `<thread>.{N}/` or stamps `Verified against`/`Verified at` into `<thread>.{N}/provenance.md` (`essay-revise` stamps the next version's ledger).
- Never escalates 3c rhetoric-lint severities, blocks on missing entity links (5d), or crashes on a missing `voice:` block.
- Never judges craft quality vaguely (always quote corpus/transcript exemplars) or lets "What's working" exempt a section from step 5e thesis-unity cuts, and never adjudicates substance via the voice tier (substance belongs to step 4c + flags 9–13).

## Scorecard kind

Emits `human-verdict` per `anvil/lib/snippets/scorecard_kind.md` (`"scorecard_kind": "human-verdict"`, `"rubric_id": "anvil-essay-v1"`, `"rubric_total": 44`, `"advance_threshold": 35`).

## Idempotence and resumability

Completed review is never re-run (content-aware check at step 1); crashed reviews recover via entry `.tmp` and `.bak` sweeps.

## Git sync (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in an installed consumer repo): if `.anvil/config.json` exists and `git.commit_per_phase` is `true`, end this phase: stage only the dirs this phase wrote, commit as `anvil(<skill>/<phase>): <thread>.{N} [<state>]`, push if `git.push` is `true`. Git failures warn and continue — never fail the phase. When the config or knob is absent, skip this step entirely (default off).

This phase's specifics:
- **Ordering**: after the staged-sidecar atomic rename (issue #350) lands `<thread>.{N}.review/`.
- **Staging target**: ONLY `<thread>.{N}.review/`, `<thread>.{N}.numeric/`, and `<thread>.{N}.hyperlinks/`.
- **Commit**: `anvil(essay/review): <thread>.{N} [REVIEWED]`.
