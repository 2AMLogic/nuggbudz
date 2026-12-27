# Memo review rubric

The reviewer scores a memo against 9 weighted dimensions summing to **44**. The threshold to advance is **≥35/44**. Any **critical flag** short-circuits the verdict — the memo is blocked regardless of total score until the flagged issue is addressed.

Intellectual honesty and reasoning quality (thesis + evidence + risk = 17/44 = 38.6%) dominate the score; dim 9 *Rhetorical economy* (weight 4) provides explicit countervailing pressure against bloat. For extended rationale, canary history, worked examples, and backwards-compat checklists, see [references/rubric-calibrations-and-rules.md](references/rubric-calibrations-and-rules.md) and [references/rubric-backchecks.md](references/rubric-backchecks.md).

## Dimensions

| # | Dimension | Weight | What it measures |
|---|---|---|---|
| 1 | **Recommendation clarity** | 5 | A single unambiguous recommendation (invest / pass / conditional) with stated check size or scope. A reader should extract the ask in one sentence. |
| 2 | **Thesis coherence** | 6 | A falsifiable thesis (what must be true for this to work). Supporting claims are logically chained, not just listed. |
| 3 | **Evidence quality** | 6 | Claims backed by primary sources, data, or named references. Numbers are sourced. Assertion is distinguished from research. |
| 4 | **Risk honesty** | 6 | Top 3–5 risks are named explicitly with mitigations or acknowledged residual exposure. Pro-forma risk sections that list only weak risks score low. |
| 5 | **Market & competitive framing** | 4 | TAM/SAM/SOM (or equivalent), competitive landscape, and a credible "why now" — sized to the artifact, not boilerplate. |
| 6 | **Financial reasoning** | 5 | Unit economics, capital efficiency, scenario math. Early-stage: clear sensitivity to key assumptions. Later-stage: defensible model. |
| 7 | **Scope discipline** | 4 | The memo stays within its declared scope (no scope creep into adjacent deals, no kitchen-sink appendices that dilute the argument). Length is within the declared `target_length` if set (default: reasonable for the decision being made). |
| 8 | **Prose & structure** | 4 | Navigable headings, tight prose, no jargon-without-definition, exhibits referenced from body. Lowest weight by design — substance over style. |
| 9 | **Rhetorical economy** | 4 | Does every paragraph carry weight the argument needs? Could the same argument land in fewer words? Are the most important claims surfaced early? Is hedging proportional to genuine uncertainty, not used as a cushion? Could a busy reader extract the recommendation in 90 seconds? |
| | **Total** | **44** | Advance threshold: ≥35 |

**Artifact-type overlays & per-doc recalibration (#233, #286, #296).** When `<project>/BRIEF.md` declares `artifact_type` on a document entry, `anvil/skills/memo/lib/rubric_overlays.py::select_overlay_for_thread` loads `anvil/skills/memo/rubric_overlays/<artifact-type>.json` (`investment-memo` is identity / zero-impact). Per-doc `rubric_overrides:` (`dim_1_calibration`, `dim_5_calibration`, `dim_6_calibration`, `dim_7_calibration`, `dim_8_calibration`, etc.) appends `"calibration applied: <text>"` to the dimension justification (`SKILL.md` §"Rubric overrides and non-investment-memo shapes"). Composition order: base /44 rubric → artifact-type overlay → per-doc `rubric_overrides` (last-wins). See [references/rubric-calibrations-and-rules.md](references/rubric-calibrations-and-rules.md#artifact-type-overlays--per-doc-rubric_overrides-233-286-296).

## Dim 1 — `recommendation_target: undecided` calibration

**Trigger (#348, #837).** Via `anvil/lib/project_brief/thread.py::load_recommendation_target_resolved(thread_dir, project_dir, slug)` (thread-level `<thread>/BRIEF.md` checked first, then project-level `<project>/BRIEF.md` `documents:` entry; recorded in `_summary.md.recommendation_target_resolved.source`), when `recommendation_target: undecided` resolves, dim 1 scores **decision-framework clarity** instead of recommendation commitment:

- **5/5** — names the load-bearing decision, enumerates open questions, and states falsifiable evidence that flips invest / pass / conditional.
- **4/5 (~75%)** — decision named and open questions listed, but falsifiability is partial.
- **3/5 (~50%)** — vague open questions or pseudo-recommending without committing.
- **2/5 (~25%)** — does not clearly orient around the decision.
- **0/5** — undirected exploration with no anchored decision.

**Mandatory verbatim suffix** appended to dim 1 `scoring.md` justification (ordered between artifact-type overlay suffix and per-doc `dim_1_calibration` suffix):

```
recommendation_target: undecided — scoring dim 1 on decision-framework clarity, not recommendation clarity
```

**Backwards-compat:** byte-identically inert (zero-impact) whenever `recommendation_target` is absent, malformed, non-enum, or set to `invest` / `pass` / `conditional` on the resolving surface.

## Scoring guidance

Assign an integer `0..weight` per dimension with a 1–3 sentence evidence-backed justification:

- **Full weight** — meets standard convincingly.
- **~75%** — defensible gap or one specific weakness.
- **~50%** — partial; multiple gaps or one significant weakness.
- **~25%** — present but inadequate; major rework needed.
- **0** — absent or actively misleading.

**Quoted evidence (issue #464).** Follow `anvil/lib/snippets/rubric.md` §"Dimension scoring guidance" rule 1: include ≥1 verbatim inline quote from `<thread>.md` with location anchor (`("quoted span" — §2.1)`), or `no instance of <X> found` at full weight only. Self-check `scoring.md` via `anvil/lib/evidence_check.py` (`commands/memo-review.md` step 7c); fabricated quotes must be re-derived. No weight or threshold changes.

## Citation hooks (dim 3)

Every named author-year citation and load-bearing quantitative claim (dollar amount, percentage, date, multiplier) needs one hook: (a) inline footnote naming the source, (b) `<thread>/refs/<key>.md` stub (`# TODO: source for <claim>`), or (c) explicit in-prose hedge ("reportedly", "estimated", "roughly", "~"). Applied via reviewer judgment (no automated `refs/` parser in v0):

- **Single-point deduction (-1)** — one or two missing hooks (justification MUST name specific instances).
- **Two-point deduction (-2)** — pervasive absence across multiple sections.
- **Hedged estimates** — exempt (no deduction).

### Label-once-then-ledger convention (issue #747)

When multiple claims form a **claim family** sharing one provenance status, one body-level provenance statement plus one **ledger** (`exhibits/` table or footnote list, e.g., `exhibits/exhibit-d-claim-ledger.md` tracking `founder-reported; unreplicated` metrics like `SWE-Bench Pro`) satisfies the citation-hook contract for every listed claim.

- **No-double-jeopardy clause:** once a claim family is labeled and ledgered, omitting repeated inline hedges MUST NOT incur a missing-hook deduction on dim 3. Additional inline provenance restatements are **redundant provenance** / redundant hedging priced under **dim 9** instead. Memos without claim families behave identically to pre-#747 rules. See [references/rubric-calibrations-and-rules.md](references/rubric-calibrations-and-rules.md#citation-hooks--label-once-then-ledger-137-747).

## Perspective substrate (dim 3)

Per `anvil/lib/snippets/rubric.md` §"Rubric–perspective interaction", a `<thread>.0.perspective/` (or `<thread>.{N}.perspective/`) sibling participates opportunistically in dim 3 *Evidence quality* scoring:

- **Opportunistic, not punitive:** perspective can move dim 3 **up**, never **down**. Absence of a perspective sibling is non-gating with **no new deduction** (`anvil/lib/snippets/perspective.md`).
- **Substrate-backed claims:** citing a `candidates.md` anchor id (or its `refs/<file>` pointer) counts as an inline-footnote-equivalent hook (no missing-hook deduction); stubs listed in `_meta.json.search_params.stubs_filled` are resolved.
- **Known gap escalation:** unhooked load-bearing claims in an area flagged under `notes.md` "Identified gaps" sharpen an existing citation-hook deduction.

## Refs back-check (dim 3)

When resolved refs dirs (`<thread>/refs/` and sibling `<portfolio>/research/` via `anvil/skills/memo/lib/refs_resolver.py::resolve_refs_dirs`) contain author-supplied source-of-truth materials (`cv.pdf`, `transcript-*.md`, `filing-*.pdf`), dim 3 scores a **per-instance** back-check alongside citation hooks (at least one claim checked per refs-document type):

- **`CONTRADICTED`** — **two-point (-2)** dim 3 deduction AND **critical-flag candidate** (`commands/memo-review.md` step 5; §"Critical flags").
- **`UNVERIFIED`** — **one-point (-1)** dim 3 deduction.
- **`NOT-IN-REFS`** — **no deduction** (informational).
- **`VERIFIED`** — **no deduction** (positive evidence; name `refs/<file>` or `research/<file>`).

Also validate `[[../<other-slug>/<other-slug>.latest]]` / `.N` **cross-thread references** (`cross_thread_refs.py`, `latest_resolution.py`; -1 per unresolved ref; silent when resolved). **Backward compatibility:** when no source-of-truth materials exist (only citation stubs or empty dirs), this sub-rule is **inactive** and falls back to §"Citation hooks (dim 3)". PDFs/images are presence-only unless extracted. See [references/rubric-backchecks.md](references/rubric-backchecks.md#refs-back-check-dim-3--cross-thread-references).

### Strongman back-check (dim 3)

When `strongman-against.md` exists in resolved refs dirs, classify each named objection: `ADDRESSED` (0), `PARTIALLY_ADDRESSED` (-1 dim 3, `important`), or `NOT_ADDRESSED` (load-bearing: -2 dim 3 + critical-flag candidate; non-load-bearing: -1, `important`). `strongman-for.md` calibrates **dim 2** *Thesis coherence*. Inactive when absent.

### Red-team back-check (dim 2 + dim 3)

When `<thread>.{N}.redteam/` (`commands/memo-redteam.md`) exists, its independent objections score **dim 2 + dim 3** (`DEFEATED`: 0; `SURVIVES` / `UNENGAGED`: -2 + critical flag `redteam_survives` / `redteam_unengaged` if load-bearing, -1 `important` otherwise) alongside a required `calibration.md` crosscheck (`calibration_mode`: `"strongman-crosscheck"` or `"self-derived"`). Inactive when absent. See [references/rubric-backchecks.md](references/rubric-backchecks.md#red-team-back-check-dim-2--dim-3-issue-560--913).

### Comprehension back-check (findings-only, no dimension)

`memo-comprehension` (`commands/memo-comprehension.md`, #753) performs a blind read returning **findings-only** (`major` on `GARBLED` / `MISSING` / undefined jargon; `HONEST-GAP` is a non-defect and no finding on `CLEAR` / `HONEST-GAP`; all-null `_review.json` scores, empty `critical_flags`, adds NO rubric dimension).

### Figure + hyperlink enrichment (dim 3, advisory `scope: expand`)

Always-on reviewer-prose pass emitting non-scoring `scope: expand` `comments.md` findings (`major`/`minor`/`nit`) for (1) missing or off-brand figures (`anvil/lib/figures/palette.py`), (2) missing/placeholder/inadequate alt text, (3) broken prose-to-figure refs, and (4) suggested hyperlinks (`nit`). Does not alter dim 3 /6 score; can be opted out via `rubric_overrides.dim_3_calibration`. See [references/rubric-backchecks.md](references/rubric-backchecks.md#figure--hyperlink-enrichment-dim-3-advisory-scope-expand-epic-328--333).

## Summary-detail consistency

Reviewer-judgment intra-memo back-check comparing page-1 callouts, abstracts/TL;DRs, thesis paragraphs, `What we believe`, and `§N` refs against detailed body sections (`_summary.md.summary_detail_consistency` + `findings.md`; adds no rubric dimension). Verdicts: `MATCH` (silent), `ABSENT` (`important`; `critical` if thesis), `CONTRADICTED` (**always `critical`** → critical-flag candidate `Summary-detail consistency: CONTRADICTED`), `DIVERGENT` (`suggestion` / `important`).

### Skeleton↔section derivation leg (issue #752)

Checks `<thread>.{N}/skeleton.md` root and section claims against body sections using the same `MATCH` / `ABSENT` / `CONTRADICTED` / `DIVERGENT` vocabulary (plus `important` `DIVERGENT` for undefined body jargon absent from `skeleton.md`). When `skeleton.md` is absent, emits `ran: false` with zero findings or deductions.

## Cross-thread citation back-check (dim 3)

Validates cross-thread cites (literal `<slug>/<slug>.<N>/<slug>.md`, `<slug> §X`, `output/<slug>/...`, backticked) against the cited thread's highest-`N` version (or pinned `.N`): `ANCHOR-FOUND` (0), `ANCHOR-MISSING-BUT-THREAD-PRESENT` (-1 dim 3, `important`), `THREAD-NOT-FOUND` (-1 dim 3, `important`), `ANCHOR-CONTRADICTED` (-2 dim 3 + critical-flag candidate, `critical`), `suggestion` (0). Outputs `_summary.md.cross_thread_cite_consistency` + `findings.md`. See [references/rubric-backchecks.md](references/rubric-backchecks.md#cross-thread-citation-back-check-dim-3-issue-236).

## Version drift

Deterministic cross-version check across `<thread>.{N}/`, `<thread>.{N-1}/`, and `<thread>.{N-2}/` via `anvil/skills/memo/lib/version_drift.py` (issue #746; guards against multi-revision densification like the canary's `19.9% → 25.5%` bold-word-share ratchet). Does NOT add a dimension or modify /44:

- **Seven tracked metrics**: `word_count`, `bold_span_count`, `bold_word_share`, `hedge_marker_count`, `meta_commentary_count`, `mean_sentence_length`, `exhibit_count`.
- **Three densification metrics** (`bold_word_share`, `hedge_marker_count`, `meta_commentary_count`): emit a finding at **`severity: major`, `scope: reduce`** in `comments.md` + `_summary.md.version_drift` only when increasing across **both** consecutive transitions (`N-2 → N-1` AND `N-1 → N`). Two-version threads emit observational transitions with zero findings.
- **Never sets `critical_flag`**: style-trend signal only; composes with dim 9 and `scope_distribution.reduce`.

## Length targets (dim 7)

When `<project>/BRIEF.md` declares `target_length` (`words: [min, max]` or `pages: [min, max]` converted at **600** words/page) or `target_length_overrides`, dim 7 consumes `_progress.json.metadata.target_length_resolved` (`target_length_overrides["<N+1>"]` → `target_length` → unset):

- **Calibration**: in range (`0` deduction), modest deviation (`<= ~15%`, note only), meaningful deviation (`> ~15%`, deduct). State declared range and actual count; append `(from overrides.<N>)` when `source` is `"overrides.<N>"`. When unset, fall back to `"reasonable for the decision"`.
- **Word count is primary; rendered page count is second-layer advisory (#196):** `<thread>.md` word count governs dim 7 scoring; rendered PDF page count (`_progress.json.render_gate.pages`) is a **second-layer advisory** signal recorded alongside word count when present. When layers **disagree**, word count usually binds (`render_gate` page overflow alone does not fail dim 7 unless `pages` target is binding).
- **Render-gate severity & verdict**: `memo_page_fit` emits **`error`** on `target_length.pages` misses and **`warning`** on `target_length.words` misses, surfaced verbatim in `_summary.md.render_gate`. Render-gate findings are **non-blocking** for `advance`. **Backwards-compat:** missing `_progress.json.render_gate` falls back to word-count-only scoring (`{"ran": false, ...}`).

## Dim 8 — voice-grounding calibration

**Trigger (#461):** when `<project>/BRIEF.md` declares `voice:` (`style_guide`, `vocabulary`, `values`, `corpus`), resolved via `resolve_voice_docs` (`anvil/lib/snippets/voice_grounding.md`), Dim 8 *Prose & structure* is calibrated as a triggered fixed suffix — this calibration does NOT add a tenth dimension and does NOT alter the /44 total:

- **Verbatim suffix** on dim 8 `scoring.md`: `voice grounding active — dim 8 scored against <resolved values/style_guide paths>; voice deductions must quote corpus exemplars` (ordered after artifact-type overlay, before per-doc `dim_8_calibration`).
- Every voice deduction MUST quote a corpus exemplar and run the *would I, the AI, also write this sentence?* check. Anti-stance violations feed existing critical-flag machinery; missing declared docs emit `major` findings while keeping tier ACTIVE.
- **Backwards-compat:** when `voice:` is absent/empty, Dim 8 scores **byte-identically** to pre-#461 behavior with no suffix and no `_summary.md.voice_grounding` block.

### Grade-tag leakage (issue #751)

Bracketed evidence-grade tags (`[SOLID]`, `[DERIVED]`, `[ASSUMPTION]`, `[ESTIMATE from SOLID inputs]`, `[MEDIUM]`/`[HIGH]`/`[LOW]`) belong in apparatus, never reader-facing body prose (`commands/memo-draft.md`):

- **Deduction & instance-naming:** single-point (-1) for 1–2 leaked tags; two-point (-2) for pervasive leakage. Justification MUST cite exact leaked tag locations (instance-naming requirement).
- **Exemption:** tags inside `BRIEF.md` §Sources, `exhibits/` ledgers, or `refs/<key>.md` stubs are never deducted.
- **Opt-out:** internal-audience memos can disable via `rubric_overrides` (`dim_8_calibration`). Backwards-compatible when no grade tags exist.

## Dim 9 — rhetorical economy

**Rhetorical economy** (weight: 4) checks whether every paragraph earns its space, surfacing key claims early and avoiding bloat. Independent of dim 7 (word-budget fit vs. per-word utility). Penalized anti-patterns include multi-paragraph hedges, oversized footnotes, repetitive subsections/tables/bullets, and **redundant provenance** restatements of ledgered claim families. Justifications MUST cite specific named instances.

- **Plain-language framing (#1042/#1044):** per `anvil/lib/snippets/plain_language.md` and `anvil/lib/snippets/rubric.md`, teaching-oriented on-ramps defining technical concepts in ordinary language are NOT padding and MUST NOT be deducted.

### Redundant provenance restatement (issue #747)

Once a claim family is labeled once at body level and ledgered (`exhibits/` or footnote list), the reviewer allows **one free restatement per section** for reader orientation; second+ inline restatements in the same section deduct on dim 9 (with explicit instance-naming). No-double-jeopardy applies on dim 3; pre-#747 / single-claim memos behave identically.

### Surfacing to `comments.md` (issue #242)

When dim 9 scores `< 4/4`, every cited anti-pattern instance MUST also echo as a `scope: reduce` comment in `comments.md` (inactive at `4/4`).

## Scope tagging (comments.md)

Reviewer-prose-only contract (#242) tagging every `comments.md` comment alongside severity:

- **`scope: preserve`** — edits neither adding nor removing content (clarity, typos, reordering). Default when neutral.
- **`scope: expand`** — proposes ADDING content.
- **`scope: reduce`** — proposes REMOVING or COMPRESSING content.

**Rules:**
1. **Dim 9 echo rule:** when dim 9 `< 4/4`, every cited dim 9 instance becomes a `scope: reduce` entry (`scope_distribution.reduce` must be non-empty).
2. **Expand trim-candidate rule:** any `scope: expand` comment adding ≥1 paragraph or ≥1 subsection without naming a trim candidate or confirming dim 9 budget room is **automatically downgraded from `major` to `minor`**.
3. **`verdict.md` priority rule:** when dim 9 `< 4/4`, Top 3 revision priorities include ≥1 `scope: reduce` item.
4. **Signal, composition & backwards-compat:** `_summary.md.scope_distribution` reports `{preserve, expand, reduce}` counts. Composes with **dim 9 *Rhetorical economy*** (#244 / PR #254, score-side pressure) and reviser ordering (#241). Legacy pre-#242 reviews stay valid, and revisers fall back to severity-only ordering when `scope:` is absent (prioritizing `scope: reduce` when present). See [references/rubric-calibrations-and-rules.md](references/rubric-calibrations-and-rules.md#dim-9--plain-language-framing-redundant-provenance--scope-tagging-242-244-747-10421044).

**Pending-measurement markers do not incur a dimension penalty (issue #841).** Well-formed `[PENDING <source>]` placeholders (`anvil/lib/snippets/pending_marker.md`) are never scored down on any dimension; score assuming the pending value resolves as described, and track them separately under §"Outstanding dependencies".

## Advance threshold

- **≥35/44** — advance to `READY` (subject to critical flags, lint errors, and pending-marker terminal gate).
- **<35/44** — block; revise.
- **Any critical flag set** — block regardless of total until resolved and re-evaluated.
- **Any unresolved pending marker** — does NOT block `advance`, but holds the thread at `REVIEWED` instead of `READY`.

## Outstanding dependencies (not critical flags — issue #841)

Unresolved `[PENDING <source>]` markers detected unconditionally by `anvil/lib/pending_marker.py` emit a non-blocking `pending_dependency`-typed flag (`anvil/lib/convergence.py`). They do NOT lower scores or force `advance: false`, surface as *outstanding dependencies* in `verdict.md`, hold `READY` → `REVIEWED`, and clear only when replaced by real (never fabricated) values.

## Critical flags

Set a flag whenever **a sophisticated reader would stop taking the memo seriously** (non-exhaustive):
- **Conflict of interest** — material undisclosed conflict affecting the recommendation.
- **Factual error in cited financials** — verifiable number/ratio/attribution mismatch vs. cited source.
- **Recommendation contradicts thesis** — invest recommended with unsupported thesis, or pass despite strong unrebutted thesis.
- **Risks section omits a known dealbreaker** — evidenced dealbreaker absent from risks.

## Verdict format

`verdict.md` includes: total score (`XX / 44`), decision (`advance: true | false`), critical flags (if any, 1-paragraph justification each), dimension summary table, and top 3 revision priorities (if `advance: false`).

## Output layout

```
<thread>.{N}.review/
  verdict.md       Top-level decision
  scoring.md       Per-dimension score + justification
  comments.md      Line-level comments keyed to <thread>.md
```

The review directory is **read-only once written** (`state: done` in `_progress.json`).
