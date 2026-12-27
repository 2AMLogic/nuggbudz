# paper-review — Scoring Notes, Evidence Check & Output Templates

Detailed dimension-by-dimension scoring notes, write-time self-check fallbacks, conditional `_summary.md` blocks, and rubric-version-transition templates for `paper-review` steps 5–11. The primary execution flow lives in [commands/paper-review.md](../commands/paper-review.md).

## Per-dimension scoring notes (step 5)

In addition to `anvil/skills/paper/rubric.md`:

- **Rigor (D1) & Evidence (D2)**: scored independently. A sound method with only one experiment scores high on D1 and low on D2.
- **Clarity of contribution (D3)**: scored from abstract + introduction. If the contribution is not extractable in one sentence per item — including when a narrower sub-claim displaces the brief's strongest honest claim — score below full weight. See `rubric.md` §"Dim 3 / Dim 9 — overclaiming and underclaiming are symmetric failure modes".
- **Related-work positioning (D4)**: read `\section{Related Work}` against `refs.bib`. Missing closest prior work triggers a critical flag and low D4 score. When `web_search: true` (issue #424), run 3–5 targeted searches and record discoveries in `comments.md` as `related-work`-tagged leads recommending `paper-litsearch` (never write `.bib` entries).
- **Reproducibility (D5)**: verify code/data/seed references and implementation detail (pseudocode without hyperparameters scores low).
- **Figure & table quality (D6)**: evaluate captions standalone — a caption that cannot convey the figure's point without body text loses points.
- **Citation hygiene (D8)**: verify `\cite{}` resolution to `refs.bib` and standard bibliography fields (claim-support verification belongs to `paper-audit`).
- **Prose & structural quality (D7) — default AI-tell check (issue #732, #997)**: independently of any `voice.md`, deduct for:
  1. *Self-flattering / virtue-signaling adjectives* announcing integrity/courage (*honest reversal/accounting/reading/positioning, candid take, frank assessment, uncomfortable answer, painful truth, humbling admission*).
  2. *Structural-importance announcements* (*load-bearing* / *load bearing* asserting a passage matters rather than showing what it does).
  Quote offending spans in the D7 justification. Preserve adjectives doing genuine contrastive semantic work (*hard question* vs easier one; *actual problem* vs claimed one) and literal engineering/architecture referents (actual wall/truss).
- **Prose & structural quality (D7) — subject voice-fidelity sub-pass (conditional, issue #613)**: when step 4e's cache is non-empty, run a per-subject pass over rendered participant dialogue/quotes against that speaker's transcript corpus (+ `voice_doc`). Every deduction MUST quote both the transcript passage and the drifting reconstructed line; apply the convergence-with-Claude check (*would the AI write this polished multi-clause line instead of the speaker's clipped cadence?*). Count `exemplars_quoted` and `lines_flagged` per subject for `_summary.md`, and append `"; subject voice tier active — <N> subject(s) scored against transcript corpora, subject-voice deductions must quote transcripts"` to the D7 justification. Inert when inactive.
- **Reader flow (D7) — issue #1397**: confirm step 4j's `.readerflow/` findings against the source/PDF before deducting, cite confirmed findings in D7 justification, and apply the dim 7 cap (2/4) for unresolved class-1 define-before-use findings per `rubric.md` §"Reader flow (dim 7)".
- **Rhetorical economy (D9)**: orthogonal to D7; asks "could the same argument land in fewer pages?" Flag redundant recaps, prose duplicating tables, AI-tell labels, and buried ledes. Per `anvil/lib/snippets/plain_language.md` §"Interaction with dim 9 (Rhetorical economy)", ordinary-language teaching sentences before a term's first formal use are NOT padding.
- **Underclaiming / buried-lede cold-reader check (issue #1046/#1047)**: modeled on `memo-comprehension.md`, ask while scoring D3/D9:
  1. Can a reader state the central idea from abstract + introduction alone?
  2. Is that idea the brief's strongest honest `## Strongest claim`, or a safer subsidiary result?
  3. Does the paper explain why it matters before surrounding it with qualifications?
  4. Could the title/opening describe fifty adjacent papers with noun swaps?
  If this fails, record a named **underclaiming / buried-lede** finding in `comments.md` (`major`; `blocker` if the paper's entire raison d'être is buried) and reflect it in D3/D9. Do NOT penalize bold, properly labeled synthesis/framing/research-program claims (`rubric.md` §"Ambition is not novelty inflation").
- **Audience fit (D7 / D9) — issue #1322**: check body and appendices against the declared audience using step 4i `.audience/` hits as starting evidence. `major` in body, `minor` in appendix; quote offending sentences in D7/D9 justification with fix `"delete or move to a non-published process log"`. Inert when clean.

## Write-time quoted-evidence fallback details (step 5b, issue #646)

When `uv` is not on `PATH`, `python -m anvil.lib.evidence_check` import fails, or the `.anvil` venv is not synced:
1. Emit notice: `paper-review: evidence-check skipped — uv not on PATH; performed manual quoted-span verification instead`.
2. Manually verify every inline `"..."` justification span against the resolved body (`main.tex` + `\input`/`\include` children), allowing curly→straight quote, dash (`—`/`–`/`---`/`--`), and whitespace folding plus `...`/`…` elision within `ELISION_WINDOW_CHARS`. Re-derive any non-matching justification before exiting the staging block.
3. Log a one-line `comments.md` note (`evidence-check: automated verifier unavailable (uv not on PATH); manual quoted-span verification performed this pass`).

## Conditional `_summary.md` blocks (step 10)

- **`provenance_back_check` (issue #612 — active corpus tier only)**:
  `{ran: true, dirs_resolved: [...], rows_sampled: <n>, major_findings: <n>, blocker_findings: <n>}`
  Omitted entirely when the corpus tier is inactive (no `{ran: false}` entry).
- **`subject_voice_grounding` (issue #613 — active subject tier only)**:
  `{ran: true, subjects: [{name, corpus_files_loaded, voice_doc_loaded, exemplars_quoted, lines_flagged}, …]}` (plus `missing: [...]` for declared-but-missing files). Omitted entirely when inactive.

## Rubric version transition templates (step 10b, issue #346)

Write `## Rubric version transition` into `findings.md` only when `prior_rubric_id` differs from `"anvil-pub-v2"` or when a prior sibling exists with `prior_rubric_id == None`:

- **Different stamped `rubric_id`** (e.g., `anvil-pub-v1` → `anvil-pub-v2`):
  > This iteration was scored against `anvil-pub-v2` (/44, ≥35); the prior iteration at `<thread>.{N-1}.review/` was scored against `anvil-pub-v1` (/40, ≥32). The score delta `<prior_total>/40 → <current_total>/44` is NOT directly comparable — the threshold pool, dimension count, and weighted contributions all changed. A downstream consumer reading the delta SHOULD treat the prior score as advisory only and re-anchor on the current iteration's `<current_total>/44` against the `≥35/44` threshold.
- **Legacy pre-#346 prior sibling** (no `rubric_id` stamped):
  > This iteration was scored against `anvil-pub-v2` (/44, ≥35); the prior iteration at `<thread>.{N-1}.review/` predates per-review rubric version stamping (issue #346) and was scored against `/40-legacy` — the rubric this skill shipped before the `/40 → /44` migration (likely `anvil-pub-v1`, /40, ≥32). The score delta `<prior_total>/40-legacy → <current_total>/44` is NOT directly comparable — the threshold pool, dimension count, and weighted contributions all changed. A downstream consumer reading the delta SHOULD treat the prior score as advisory only and re-anchor on the current iteration's `<current_total>/44` against the `≥35/44` threshold.
- **Matching `rubric_id` or first iteration**: omit subsection entirely.

## Venue overlay details (step 11)

When `discover_venue_rubric` returns a non-None `Rubric`, score each venue dimension in `[0, weight]` and write `<thread>.{N}.review/_review.venue.json`:
- `version_dir`: `"<thread>.{N}"`, `critic_id`: `"paper-review-venue"`, `rubric`: venue rubric `id` (e.g. `"anvil-pub-neurips-v1"`), `scores`: per-dim entries, `total`: sum (informational only; does NOT affect convergence gate), `threshold`: omit or echo YAML threshold, `verdict`: omit.
- Findings and critical flags in `_review.venue.json` feed `paper-revise` but never block the generic convergence gate. Mention the advisory score in `verdict.md`.
