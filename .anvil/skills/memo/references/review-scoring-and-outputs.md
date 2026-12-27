# memo-review — Sidecar Outputs, `findings.md` Templates & Schemas

Full field dictionaries and `findings.md` / `verdict.md` / `comments.md` output shapes for [memo-review.md](../commands/memo-review.md) steps 8–10.

## `_summary.md` top-level blocks (step 9)

All blocks below sit at the top level of `_summary.md` (ONLY mechanical source/artifact checks live inside `lint`):

- **`rubric` (#346)**: `{id, total, advance_threshold, dimensions, prior_rubric_id?, prior_rubric_inferred?}`. Omit `prior_rubric_id` on iteration 1; set `prior_rubric_id: null` + `prior_rubric_inferred: "/40-legacy"` when prior sibling lacks `rubric_id`. Non-blocking metadata (`critical_flag` unaffected).
- **`lint`**:
  - `memo_image_refs` (#146): `{ran, errors, warnings, errors_by_path, warnings_by_path}`. `errors > 0` sets `critical_flag: true` (`memo_image_refs_lint`).
  - `refs_pdf_extraction` (#167): `{ran, reason?, remediation?, per_file?}` (`reason`: `"pdftotext not available"` or `"no PDF refs"`). Info-level only.
  - `memo_deck_parity` (#215, #553, #914): `{ran, deck_sibling, reason, warnings, infos, only_in_memo, only_in_deck, only_in_memo_economic, only_in_memo_quarantined, quarantine_violations, warnings_by_token, infos_by_token}`. Observational (`warning`-only in Phase A).
- **`render_gate` (#196)**: `{ran, reason?, pages?, page_cap?, compile_status?, pass?, errors?, warnings?, infos?, findings_by_dimension?, reasons?}`. Non-blocking info-level signal.
- **`summary_detail_consistency` (#245, #752)**: `{ran, reason?, summary_blocks_scanned?, claims_enumerated?, findings_count?, findings_by_severity?, findings?, critical_flag_candidate?, skeleton_derivation?}`. `skeleton_derivation` carries `{ran, reason?, claims_enumerated?, findings_count?, findings_by_severity?, findings?, critical_flag_candidate?}`. `critical_flag_candidate == true` appends `summary_detail_consistency` or `skeleton_derivation` to `critical_flag_notes`.
- **`scope_distribution` (#242)**: `{preserve, expand, reduce}` comment counts. Observational in v0; if `reduce == 0` while Dim 9 `< 4`, the review is malformed and should re-run.
- **`cross_thread_cite_consistency` (#236)**: `{ran, reason?, cites_enumerated?, findings_count?, findings?, critical_flag_candidate?}`. `ANCHOR-CONTRADICTED` triggers `cross_thread_cite_consistency` in `critical_flag_notes`.
- **`strongman_back_check` (#330)**: `{ran, reason?, strongman_against_files_scanned?, strongman_for_files_scanned?, objections_enumerated?, findings_count?, findings_by_severity?, findings?, critical_flag_candidate?}`. Load-bearing `NOT_ADDRESSED` triggers `strongman_back_check` in `critical_flag_notes`.
- **`recommendation_target_resolved` (#348, #837)**: `{value, applied, source}` (`source` in `"thread"|"project"|"default"`). Never triggers `critical_flag`.
- **`voice_grounding` (#461)**: emitted ONLY when `voice:` is active (`{ran: true, docs_loaded, exemplars_quoted, missing?}`); omitted completely when inactive.
- **`rubric_overrides` (#233, #265)**: `{ran, reason?, memo_subtype?, calibrations_applied?, target_length_present?, unknown_keys?}`. Never triggers `critical_flag`.
- **`rubric_overlay` (#286, #394)**: `{artifact_type, weight_adjustments, calibration_prose}` when an overlay loaded (`ran: false` or omitted otherwise).
- **`version_drift` (#746)**: `VersionDriftResult.to_dict()` (`ran, reason?, current_version?, prior_version?, earliest_version?, metrics?, transitions?, findings_count?, findings?`). Never sets `critical_flag`.
- **`scorecard_lint` (#392)**: `{ran: true, findings: [{code, severity, detail, message}, ...]}`. Persistent errors set `critical_flag: true` (`scorecard_arithmetic_lint`) and mirror compact strings into `_meta.json.scorecard_lint`.

## `findings.md` subsection templates (steps 9, 9b, 9c)

Every subsection below is ALWAYS emitted (using explicit skip prose when inactive), except `## Rubric version transition` and `## Operator rejection`, which are emitted ONLY when triggered:

- **`## Parity-lint findings (memo↔deck, optional)`**: numbered `**[warning]**` lines, `_Skipped: no deck sibling found at portfolio root; parity check inactive._`, or `_No parity-lint findings._`.
- **`## Summary-detail consistency findings`**: numbered `**[critical|important|suggestion]** <VERDICT> — claim N ...` + `Suggested fix:`, `_Skipped: no callout / abstract / thesis block identified in <thread>.md; summary-detail consistency check inactive._`, or `_No summary-detail consistency findings._`.
- **`## Skeleton derivation findings` (#752)**: matching format, or `_Skipped: no skeleton.md in version dir; skeleton→body derivation check inactive..._`.
- **`## Cross-thread cite consistency findings` (#236)**: numbered `**[critical|important|suggestion]** <VERDICT> — ...`, `_Skipped: no cross-thread citations identified..._`, or `_No cross-thread cite consistency findings._`.
- **`## Strongman back-check findings` (#330)**: numbered findings (`strongman-against.md files scanned`, `strongman-for.md files scanned`, `Objections enumerated`), `_Skipped: no strongman-for.md or strongman-against.md files found..._`, or `_No strongman back-check findings._`.
- **`## Version drift findings` (#746)**: numbered `**[major]**` ratchet findings (`Compared: <thread>.1 → .2 → .3`), `_Skipped: first version of thread (N=1); no prior version to compare._`, or `_No version drift findings._`.
- **`## Rubric version transition` (step 9b, conditional #346)**: emitted when `prior_rubric_id != "anvil-memo-v2"` or `prior_rubric_id == null` with prior sibling present (`/40-legacy`), noting prior vs. current pool (`/40` or `/40-legacy` vs `/44`, `≥35/44`) is not directly comparable. Observational only.
- **`## Operator rejection` (step 9c, conditional #754)**: emitted when reviewed `_progress.json.metadata.revision_mode` is `"operator_reject"` or `"operator_reject_plan_then_apply"`, quoting `metadata.reject_reason` verbatim as observational rubric-calibration signal (zero score impact).

## `verdict.md` NO-GO shape (#559) vs. standard shape

When `no_go_critical_flag == true`, replace `Total` + `Decision` with `# NO-GO — terminal`, `**Verdict**: NO-GO`, `**Iteration**: <N>`, `**Triggering flag**: <type>`, `**Source critic**: <critic>`, `## Kill rationale` (verbatim flag justification), `## Evidence`, and `## Operator override` (`memo-revise <thread> --override-no-go "<reason>"`). Omit Dimension summary table and Top 3 revision priorities.
