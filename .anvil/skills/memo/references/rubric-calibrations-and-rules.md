# Memo Rubric — Calibrations, Drift & Scope Reference Details

Extended rationale, worked examples, precedence rules, and compatibility notes for the scoring calibrations and non-scoring rules summarized in [rubric.md](../rubric.md).

## Artifact-type overlays & per-doc `rubric_overrides` (#233, #286, #296)

- **Overlays (#286)**: when `<project>/BRIEF.md` lists a thread's `artifact_type` (`investment-memo`, `position-paper`, `tactical-plan`, `vision-document`, `descriptive-thesis`), `anvil/skills/memo/lib/rubric_overlays.py::select_overlay_for_thread` loads `anvil/skills/memo/rubric_overlays/<artifact-type>.json`. `investment-memo` is identity (zero deltas).
- **Precedence**: base /44 rubric → artifact-type overlay → per-doc `rubric_overrides` (`dim_N_calibration` appended as `"calibration applied: <text>"`). Unlisted or stray threads receive no overlay. See `SKILL.md` §"Rubric overrides and non-investment-memo shapes" for full schemas and worked synthesis-brief / feedback-memo examples.

## Dim 1 `recommendation_target: undecided` calibration (#348, #837)

- Resolved via `anvil/lib/project_brief/thread.py::load_recommendation_target_resolved(thread_dir, project_dir, slug)` checking legacy thread-level `<thread>/BRIEF.md` first, then `<project>/BRIEF.md` `documents:` entry, recording `source` (`"thread"` / `"project"` / `"default"`) in `_summary.md.recommendation_target_resolved`.
- Avoids penalizing pre-decision v1 memos whose job is to frame open decision questions and falsifiability criteria (`BRIEF.fresh.md.example`).
- **Inert guarantees**: missing BRIEF, malformed YAML, omitted key, non-enum values (`Undecided`, `tbd`, `?`), or decided values (`invest`, `pass`, `conditional`) keep Dim 1 byte-identical to pre-#348 behavior.

## Citation hooks & Label-once-then-ledger (#137, #747)

- **Three equal hooks**: (a) inline footnote naming source, (b) `<thread>/refs/<key>.md` stub (`# TODO: source for <claim>`), or (c) explicit in-prose hedge ("reportedly", "estimated", "roughly", "~").
- **Label-once-then-ledger claim families (#747)**: one body-level provenance statement pointing to one ledger (`exhibits/` table or footnote list) satisfies the hook contract for every claim in the family (`no-double-jeopardy`: deleting repeated inline caveats once ledgered MUST NOT trigger missing-hook deductions). Backwards-compatible when memos have only one-off claims.
- **Worked Exhibit-D ledger shape** (`exhibits/exhibit-d-claim-ledger.md`): body states `"Every metric in this section is founder-reported and unreplicated by the drafter; Exhibit D lists each claim with its verification status."`, backed by ledger rows listing Claim / Value / Source / Status (`SWE-Bench Pro pass-rate retention`, `SWE-Bench Pro cost ratio`, `Time-to-first-edit`, etc.).

## Perspective substrate (#189)

- Anchored in `anvil/lib/snippets/rubric.md` §"Rubric–perspective interaction" and `anvil/lib/snippets/perspective.md`.
- Asymmetric by design: **opportunistic, not punitive** (moves dim 3 **up**, never **down**; zero penalty when absent).
- Citing a `candidates.md` anchor id (or its underlying `refs/<file>` pointer) counts as an inline-footnote-equivalent hook; resolved stubs tracked via `_meta.json.search_params.stubs_filled` no longer count as unhooked. Unhooked claims in a domain explicitly flagged in `notes.md` "Identified gaps" sharpen an existing §"Citation hooks (dim 3)" deduction.

## Version drift (#746)

- Computed across `<thread>.{N}/`, `<thread>.{N-1}/`, and `<thread>.{N-2}/` by `anvil/skills/memo/lib/version_drift.py::compute_drift`.
- **Rationale**: per-version scoring isolation prevents reviewers from seeing multi-version style drift — e.g., the studio sentinel canary whose `bold_word_share` ratcheted `19.9% → 20.7% → 25.1% → 25.5%` across four revisions even with Dim 9 active.
- **Seven tracked metrics**:
  - Contextual only (never emit findings): `word_count`, `bold_span_count`, `mean_sentence_length`, `exhibit_count`.
  - **Densification metrics** (emit a finding at `severity: major`, `scope: reduce` in `comments.md` + `_summary.md.version_drift` ONLY when increasing in **both** consecutive transitions `N-2 → N-1` AND `N-1 → N`): `bold_word_share`, `hedge_marker_count` (lexicon: `reportedly`, `roughly`, `founder-reported`, `unreplicated` + parenthetical caveats like `(unconfirmed)`), `meta_commentary_count` (`as noted above`, `as previously mentioned`, `to reiterate`, etc.).
- Two-version threads still emit `transitions.prior_to_current` observationally with zero findings. Never sets `critical_flag`.

## Length targets & render-gate advisory (#121, #145, #196)

- Spec form: `target_length: { "words": [min, max] }` primary; `{ "pages": [min, max] }` converted at **600 words/page** (`pages: [3, 4]` ≡ `words: [1800, 2400]`).
- Resolution order: `target_length_overrides["<N+1>"]` → `target_length` → unset; reviewer consumes `_progress.json.metadata.target_length_resolved` and appends `(from overrides.<N>)` when `source` is `"overrides.<N>"`.
- Deviation bands: in range (`0` deduction), modest (`<= ~15%`, note only), meaningful (`> ~15%`, deduct + explain).
- **Render gate (#196)**: word count of `<thread>.md` is **primary**; rendered PDF page count (`_progress.json.render_gate.pages` via `memo-render`) is a **second-layer advisory**. When both exist, Dim 7 records both counts. `render_gate.gate(kind="memo")` `memo_page_fit` emits **error** for explicit `target_length.pages` misses and **warning** for `target_length.words` misses, surfaced verbatim in `_summary.md.render_gate`. **Non-blocking for `advance`** and backwards-compatible when `_progress.json.render_gate` is absent (`{"ran": false, "reason": "no render_gate block in _progress.json"}`).

## Dim 8 — voice-grounding & grade-tag leakage (#461, #751)

- **Voice grounding (#461)**: triggered by `<project>/BRIEF.md` `voice:` (`style_guide`, `vocabulary`, `values`, `corpus`) parsed via `VoiceDocs` and `resolve_voice_docs` (project root first; see `anvil/lib/snippets/voice_grounding.md`). Declared-but-missing docs emit `major` findings while keeping tier ACTIVE. Anti-stance violations feed existing critical-flag machinery (quoting `values` doc). When `voice:` is absent/empty, Dim 8 is byte-identical to pre-#461 behavior and `_summary.md.voice_grounding` is omitted.
- **Grade-tag leakage (#751)**: bracketed provenance markers (`[SOLID]`, `[DERIVED]`, `[ASSUMPTION]`, `[ESTIMATE from SOLID inputs]`, `[HIGH]`/`[MEDIUM]`/`[LOW]`) belong in `BRIEF.md` §Sources, `exhibits/` ledgers, or `refs/<key>.md` stubs — NOT body prose (`-1` for 1–2 leaked tags, `-2` for pervasive leakage, naming exact locations). Internal-audience threads can opt out via `rubric_overrides.dim_8_calibration`.

## Dim 9 — plain-language framing, redundant provenance & scope tagging (#242, #244, #747, #1042/#1044)

- **Plain-language teaching exemption (#1042/#1044)**: per `anvil/lib/snippets/plain_language.md`, explaining a concept in plain words before naming/defining a technical term is NOT padding (ask: *would deleting it remove needed reader on-ramp or only words?*). Distinct from `memo-draft` step 5f's skeleton jargon gate and `memo-comprehension`.
- **Redundant provenance allowance (#747)**: once a claim family is labeled at body level and ledgered in `exhibits/`/footnotes, **one** inline restatement per new `##`/`###` section is permitted as reader reorientation; second and subsequent inline restatements in the same section incur Dim 9 deductions (naming exact locations).
- **Scope tagging (#242)**: every `comments.md` entry carries `scope: preserve | expand | reduce`. When Dim 9 < 4/4, every cited Dim 9 anti-pattern echoes as a `scope: reduce` comment (`scope_distribution.reduce == 0` with `dim 9 < 4` is malformed — re-run), and `verdict.md` top-3 priorities must include ≥1 `scope: reduce` item. `scope: expand` additions ≥1 paragraph/subsection missing a trim candidate or budget justification downgrade from `major` to `minor`. Phase A is reviewer-prose-only (reviser #241 prioritizes `scope: reduce` before `scope: expand`, falling back to severity-only for legacy pre-#242 reviews).
