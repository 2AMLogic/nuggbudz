# paper-review — Pre-Flight Checks & Sidecar Reference

Detailed contracts, edge cases, suppression rules, and tooling-absent manual fallbacks for `paper-review` steps 3 and 4b–4l. The primary execution flow lives in [commands/paper-review.md](../commands/paper-review.md).

## Non-Python-driver sidecar fallback details (step 3, issue #645)

`staged_sidecar` is a Python context manager. A manual/agent review session with no orchestrating Python driver cannot hold its `with` block open across discrete file writes, so it uses one of two tiers in preference order:

1. **Primary — `python -m anvil.lib.sidecar` CLI shim**:
   - In an installed consumer repo, prefix with `uv run --project .anvil`. In the anvil source repo, bare `python -m anvil.lib.sidecar` works directly.
   - `stage <thread>.{N}.review` prints `.<thread>.{N}.review.tmp/` and refuses with nonzero exit if `<thread>.{N}.review/` already exists.
   - Write all 8 required files into the printed staging path, never into `<thread>.{N}.review/`.
   - `commit <thread>.{N}.review --required verdict.md,scoring.md,comments.md,findings.md,_review.json,_summary.md,_meta.json,_progress.json` verifies the manifest and atomically renames staging → final (exits 1 and preserves staging dir on missing files).
   - `cleanup <thread>.{N}.review` performs the parallel-safe stale-staging sweep (issue #376).

2. **Last resort — manual `mv`-based staging** (when `python`/`uv` is unavailable):
   - Sweep leftover `rm -rf .<thread>.{N}.review.tmp/` at entry.
   - `mkdir .<thread>.{N}.review.tmp/` and write every required file into it, writing `_progress.json` last.
   - Verify full file count via `[ "$(ls -1 .<staging-dir> | wc -l)" -eq 8 ]` (or an `ls`-based check rather than per-file `[ -f ]`, which can false-negative under restricted-`stat` sandboxes).
   - `mv .<thread>.{N}.review.tmp <thread>.{N}.review` as the last step (same-filesystem POSIX directory rename is atomic).
   - Stamp `_meta.json` with `"atomicity_fallback": "manual-mv"` (or record a one-line `comments.md` note) so the manual staging is distinguishable from an unsafe direct write.

## `--rescore-mode <rescore-id>` details (issue #368)

- Re-derives `final_dir` to `<thread>.{N}.review.rescore-<rescore-id>` (`staging_path_for` yields `.<thread>.{N}.review.rescore-<rescore-id>.tmp/`).
- Reads `prior_rubric_id` from `<thread>.{N}.review/_meta.json` (not `<thread>.{N-1}.review/`), falling back to `--legacy-rubric` when the legacy review lacks `rubric_id`.
- Stamps `_meta.json` with `rescore_state: "completed"`, `rescore_id: "<rescore-id>"` (overwriting `"scheduled"` left by `anvil:rubric-rebackport --rescore --apply`), preserving/adding `rescore_source: "anvil:rubric-rebackport"`.
- Never mutates `<thread>.{N}.review/`.

## Pre-flight checks (steps 4b–4l)

### Step 4b: Render-gate (`anvil/lib/render_gate/`)
- **Inputs**: `pdf_path=<thread>.{N}/main.pdf` (from `paper-audit`'s convergence compile, capped at 5 `pdflatex` passes), `log_path=<thread>.{N}.audit/compile-log.txt`, `source_paths=ResolvedTex.files` (from step 4 `resolve_tex_inputs` — never `[main.tex]` alone), `page_cap=None` (overridable via `<thread>/.anvil.json: render_gate.page_cap`), `overfull_threshold_pt=5.0`, `placeholder_patterns=None` (`DEFAULT_PLACEHOLDER_PATTERNS`).
- **Audit-first fail-open**: if `main.pdf` / `compile-log.txt` are absent, print `paper-review: render-gate skipped — main.pdf / compile-log.txt not present; run paper-audit first` and continue without gate enforcement.
- **Outputs**: write `GateResult.to_json()` to `_gate.json`; cache `GateResult` for `_summary.md` and step 6/7; if `passed=False`, append `render_gate_<dim>` critical flags via `GateResult.to_review(...).critical_flags`.

### Step 4c: Numeric-consistency check (`anvil/lib/numeric_consistency`)
- Invoke `uv run --project .anvil python -m anvil.lib.numeric_consistency <thread>.{N}/ --write-review` (pass `--body <path>` for non-standard entry points).
- Pure-stdlib claim-vs-claim arithmetic check over numbers (`$2.3B`, `42%`, `8x`, bare counts) and arithmetic claims (`N-point spread/gap/lead`, `X points ahead/behind`, `X% more/less/of`, `Nx speedup`) in a ±1 paragraph window, plus two cross-section kinds (issue #1399): `quoted_variant` (same quantity at different rounding/range across sections) and `unbridged_headline_pair` (near-identical decimal pair without a bridge; skips pairs with distinguishing mesh/case/model qualifiers). Confirm each hit is the same quantity before deducting. Tolerance: ±1 unit or ±5% relative.
- **Split-file papers (issue #1634)**: the text checked is `main.tex` with each resolved `\input`/`\include` child expanded where it stands (`anvil/lib/tex_includes.py::flatten_tex_inputs`, same include rules as step 4). Sections, the ±1 paragraph window and bridging sentences run across file boundaries. A finding in a child reports that file (`path`, `evidence_span: sections/<name>.tex:L<n>`) and the JSON lists every file read under `files`. A single-file paper reports as before.
- Writes `<thread>.{N}.numeric/_review.json` via `staged_sidecar`. Advisory only (warning severity, no critical flag). Suppress false positives per claim with `<!-- anvil-lint-disable: numeric_consistency -->` on the claim line or line above, in the same file as the claim.
- **Tooling-absent fallback (issue #646)**: emit `paper-review: numeric-consistency check skipped — uv not on PATH; performed manual claim-vs-claim cross-check instead`, validate arithmetic relationships manually across paragraphs, fold real findings into `comments.md`, and add `numeric-consistency: automated detector unavailable (uv not on PATH); manual claim-vs-claim cross-check performed this pass` to `comments.md`.

### Step 4d: Provenance back-check (conditional — issue #612)
- Calls `anvil/lib/project_brief/voice.py::resolve_corpus_dirs(<project_dir>)` per `anvil/lib/snippets/provenance.md` §Section 1.
- When active (≥1 resolved dir): verify `metadata.corpus_dirs_resolved` in `<thread>.{N}/_progress.json`; spot-sample 5–10 rows from `<thread>.{N}/provenance.md` (§Section 3). If `Line range` drifted but `Anchor` matches intact elsewhere in the file (§Section 4a), note `"Line range hint stale, recommend paper-audit"` instead of flagging `blocker`.
- Emit `kind: judgment` findings with `evidence_span: provenance.md:L<N>` quoting both claim and cited passage. Unresolvable file or missing `provenance.md` → `major`; passage contradicts/fails to support claim → `blocker`. Exhaustive checking is `paper-audit` step 5b (`.corpus-audit/`).
- Declared-but-missing dirs (`missing: true`) → `major` finding. Inactive (`corpus:` absent/null/empty) → byte-identical to pre-#612.

### Step 4e: Subject voice grounding (conditional — issue #613)
- Calls `resolve_subject_voice_docs(<project_dir>)` per `anvil/lib/snippets/voice_grounding.md` §"Subject voice tier".
- Owns cadence/voice fidelity only (substance belongs to step 4d). When active, load each subject's `corpus` and optional `voice_doc`, check `metadata.subject_voice_exemplars` in `<thread>.{N}/_progress.json`, flag declared-but-missing files as `major`, and cache for step 5/6/10. Inactive when `subjects` is absent/empty.

### Step 4f: External-artifact verification gate (conditional — issue #663)
- Calls `anvil/skills/paper/lib/artifact_verify.py::discover_artifact_verify(<thread>)` reading `<thread>/.anvil.json` `artifact_verify` (`{commands, cwd, timeout_s}`, default 300s).
- When `declared == False`: no-op (byte-identical to pre-#663).
- When declared: runs ALL commands in `verify(config, thread_dir=<thread>)` without short-circuiting; writes `_artifact_verify.json` (advisory inspection file, not in required manifest). Failed command → `artifact_verify_<n>` critical flag via `to_review(...).critical_flags` (`Verdict.BLOCK`). Unresolvable `cwd`/executable → fail-open stdout warning + `major` finding in `comments.md` (not a critical flag).

### Step 4g: Pending-marker gate (deterministic, unconditional — issue #842)
- Invoke `uv run --project .anvil python -m anvil.lib.pending_marker <thread>.{N}/ --write-review` (`--body <path>` for adopted legacy threads).
- Writes `<thread>.{N}.pending/_review.json` with a non-blocking `pending_dependency` `CriticalFlag` (filtered out by `convergence.blocking_critical_flags`) when `[PENDING <source>]` / `[PENDING: <source>]` markers exist. Never deduct dimension scores for well-formed markers; cache `outstanding_sources`, `resolved_sources` (from BRIEF `pending_sources:`), and `pass` for step 7 (READY gate) and step 9 (`verdict.md`).
- **Split-file papers (issue #1634)**: scans `main.tex` and every resolved `\input`/`\include` child; a commented-out include is not followed. A marker in a child holds READY like one in `main.tex` and is reported with that file (`path`, `evidence_span: sections/<name>.tex:L<n>`); the JSON lists every file read under `files`.
- Suppress literal examples with `<!-- anvil-lint-disable: pending_marker -->` on the marker line or the line above, in the same file as the marker.
- **Tooling-absent fallback**: emit notice, manually scan `main.tex` and its `\input`/`\include` children for case-sensitive `[PENDING <source>]` / `[PENDING: <source>]` (never bare `[PENDING]`), record any found in `verdict.md` + hold READY in step 7 (without forcing `advance: false` or inventing values), and note fallback in `comments.md`.

### Step 4h: BRIEF/refs evidence drift (advisory-only — issue #857)
- Invoke `uv run --project .anvil python -m anvil.lib.evidence_drift check <thread>/ <thread>.{N}/`.
- Compares current `BRIEF.md` and `<thread>/refs/**` mtimes against `_progress.json.metadata.evidence_snapshot`. On `EVIDENCE-DRIFT`, cache `changed_paths` for `verdict.md` step 9. On `NO-SNAPSHOT` or `CLEAN`, emit no note. Never gates or scores.
- **Tooling-absent fallback**: emit one-line stdout notice and omit `verdict.md` note (no manual fallback obligation).

### Step 4i: Audience-fit pre-flight (advisory-only — issue #1322)
- Invoke `uv run --project .anvil python -m anvil.lib.audience_check <thread>.{N}/ --write-review` (`--body <path>` override supported).
- Reports `governance_vocabulary`, `private_locator`, and `unlinked_artifact_path` tagged `body` or `appendix`, writing `<thread>.{N}.audience/_review.json` (`kind: tool_evidence`, `critic_id: "audience"`, `score=None`, no critical flags). Exit `1` is informational.
- URL provenance for `unlinked_artifact_path`: `anvil_json` / `brief` (`declared`) yields concrete `\href` fixes; section-local candidate (`derived`, issue #1329) yields unconfirmed candidate naming `public_repo_url_source`.
- Suppress intentional quotes with `<!-- anvil-lint-disable: audience_check -->` or `% anvil-lint-disable: audience_check`.
- **Tooling-absent fallback**: emit notice, read body + appendices manually for the three classes, fold hits into `comments.md`, and log fallback note.

### Step 4j: Reader-flow lens details (issue #1397, #1419, #1432, #1437)
- **Recurrence measure (issue #1419)**: after the lens returns, if `<thread>.{N-1}.readerflow/_review.json` exists, call `anvil/skills/paper/lib/readerflow_recurrence.py::recurrence(prior_findings, current_findings)`. Counts `major` + `minor` (not `nit`) matching one-to-one (normalized `evidence_span` similarity >= 0.8, else same `dimension` with span containment). Record `{prior_version, prior_total, recurring, share}` under `recurrence` in `.readerflow/_meta.json` and one line in `comments.md`. Never pass the prior sidecar to the subagent.
- **Class 8 (caveat widening)**: when `paper-revise` supplies a reworded-caveats list, the scoring pass checks each modified quantifier/causal connective/scope phrase against underlying evidence and records drifts as `major` findings tagged `class 8` in `.readerflow/`.
- **Tooling-absent / no-PDF fallback**: emit notice, read body once front to back against declared audience for classes 1–7 and 9 (noting fresh context cannot be simulated by hand), fold hits into `comments.md` and dim 7, skip `.readerflow/`, and record fallback note in `comments.md`.

### Step 4k: Reader-flow lint (advisory-only — issue #1401)
- Invoke `uv run --project .anvil python -m anvil.lib.reader_flow_lint <thread>.{N}/ --write-review`.
- Heuristic text-order lint (`define_before_use`, `variant_pair`, `roadmap_order`) writing `<thread>.{N}.readerflowlint/_review.json` (`minor`, `nit` when suppressed via `anvil-lint-disable: reader_flow_lint`, `score=None`, no critical flag). Confirm hits before deducting in dim 7.
- **Tooling-absent fallback**: emit notice, scan body manually for the three classes, fold hits into `comments.md`, and log fallback note.

### Step 4l: Float-proximity pre-flight (advisory-only — issue #1398)
- Invoke `uv run --project .anvil python -m anvil.lib.float_proximity <thread>.{N}/ --write-review`.
- Reads `<stem>.aux` (`lof`/`lot`/`toc`, plus every `\@input` child `.aux` a `\include` build writes — issue #1646) and `<stem>.pdf` via `pdftotext` in version dir or `build/`; reports body floats >1 page or in another section from first text mention (`<thread>.{N}.floats/_review.json`, `minor`, `score=None`, no critical flag). Fail-open when `.aux`, `.pdf`, `pdftotext`, or `uv` is missing (no manual fallback needed). A referenced child `.aux` that cannot be read is named in `missing_aux` (CLI JSON and stderr) and in the score justification; the readable part is still scanned.
