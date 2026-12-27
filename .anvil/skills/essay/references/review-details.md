# essay-review — Reference Details

Detailed rationale, edge cases, and JSON block specifications for `essay-review`. The primary execution procedure lives in [commands/essay-review.md](../commands/essay-review.md).

## Migrated-corpus recovery & Non-Python-driver sidecar fallback (step 1, issues #350, #645, #881)

### Why both entry sweeps are mandatory
`essay-review` is markdown-driven with no Python driver: the window between `stage_replace` and `commit_replace` spans multiple discrete file-write calls, so session death mid-window leaves `<thread>.{N}.review/` absent (moved aside to `.<thread>.{N}.review.bak/`). Running `cleanup_one_staging` (`.tmp` sweep) and `recover_interrupted_replace` (`.bak` restore) unconditionally before the idempotency check ensures both crash shapes recover cleanly without stranding legacy `review.md`. Both `stage_enter` and `commit_staged` refuse with `FileExistsError` if an orphaned `.bak` remains on disk.

### Foreign-content replace details (`stage_replace` / `commit_replace` / `abort_replace`)
- `stage_replace` re-verifies `_has_recognizable_review` (refusing via `FileExistsError` if a real anvil review is already present), moves the foreign dir to `.bak`, and seeds staging with preserved files (e.g. `review.md` copied byte-identical).
- `commit_replace` verifies the merged manifest (`["review.md", "verdict.md", "scoring.md", "comments.md", "_summary.md", "_gate.json", "_meta.json", "_progress.json"]`), atomically swaps staging into `<thread>.{N}.review/`, and removes `.bak`. Legacy `review.md` remains discoverable by `anvil:rubric-rebackport` and `project-migrate --adopt-review` (`adopt_review.py`).
- `abort_replace` restores `.bak` untouched on caught mid-window errors; cross-session death is handled by the next run's `recover_interrupted_replace`.

### Manual `mv`-based fallback (last resort when `python`/`uv` is unavailable)
1. Sweep any leftover `rm -rf .<thread>.{N}.review.tmp/`.
2. `mkdir .<thread>.{N}.review.tmp/` and write all required files into it, writing `_progress.json` last.
3. Verify the full required file count via `[ "$(ls -1 .<staging-dir> | wc -l)" -eq 7 ]` (or an `ls`-based check rather than per-file `[ -f ]`, which can false-negative under restricted-`stat` sandboxes).
4. Execute `mv .<thread>.{N}.review.tmp <thread>.{N}.review` as the last step (same-filesystem POSIX directory rename is atomic).
5. Stamp `_meta.json` with `"atomicity_fallback": "manual-mv"` so the manual pass is auditable.

(If an orchestrator harness intercepts writes to `verdict.md`/`scoring.md`/`comments.md`, use a Bash heredoc into the staging dir per `anvil/lib/snippets/critics.md` §"Orchestrator output-file guard collisions".)

## Rhetoric lint consumer-rule resolution (step 3c, issues #463, #468, #479)

Call `anvil.lib.project_brief.resolve_rhetoric_rules(<project_dir>)` once using the same `<project_dir>` as step 4:
- **`None` returned** (no BRIEF, no `voice:` block, or no `rhetoric_rules` sub-key): omit `extra_rules_path=` so `DEFAULT_RHETORIC_RULES` applies byte-identically.
- **Resolved entry with `missing == False`**: pass `extra_rules_path=entry.paths[0]`.
- **Resolved entry with `missing == True`**: still pass `extra_rules_path=<project_dir>/<entry.declared>` (or the absolute declared path) so `lint_rhetoric` gracefully degrades to defaults plus one warning finding reflected in `_gate.json` `rhetoric.warnings`.
- Note kwarg asymmetry: `memo-render` routes via `render_gate.gate(kind="memo", rhetoric_rules_path=...)`, whereas `essay-review` calls `lint_rhetoric` directly with `extra_rules_path=`. Findings are always warning-ceiling; never escalate severities or force `advance: false` from lint output alone.

## Voice grounding, self-exclusion, and claim-ledger details (steps 4–4d)

- **Author voice self-exclusion & thin-corpus guard (step 4, issue #890)**: `resolve_voice_docs(<project_dir>, exclude_self_slug=<thread>)` prevents circular calibration against `<thread>`'s own published file (either automatic `YYYY-MM-DD-<thread>` filename inference or `voice_corpus_exclude` on the `documents:` entry). If `< 2` exemplar paths remain after exclusion (0 or 1), append `"; corpus thin after self-exclusion — <N> exemplar(s) remain, calibration reliability reduced"` to the dim 2 suffix and record `corpus_thin: true, remaining_exemplars: <N>` in `_summary.md.voice_grounding`.
- **Subject voice grounding (step 4b, issue #598)**: `resolve_subject_voice_docs(<project_dir>)` activates independently of author voice; declared-but-missing transcripts/voice_docs → `major` finding per subject. Inactive when `subjects` is absent/empty (silence, not a defect).
- **Provenance back-check & anchor-drift check (step 4c, issues #611, #868)**: run `python -m anvil.lib.provenance_anchor check <thread>.{N}/provenance.md <corpus_root> [...]` over the full table before sampling. `DRIFTED` rows get a `comments.md` note (`"Line range hint stale — anchor drift, run essay-revise to repoint mechanically"`) and are read at the resolved location if sampled. `unresolvable` / missing `provenance.md` / missing corpus dir → `major`; unsupported claim → `blocker`.
- **Claim ledger batching (step 4d, issue #1198)**: activates whenever `<thread>.{N}/provenance.md` has ≥1 row (including `derived`-only ledgers). `claim_ledger check` surfaces `NEVER_VERIFIED` and `NEEDS_REVERIFY` (`priority_lines`); check every priority row in the same pass, never stamp `<thread>.{N}/provenance.md` directly, and list clean priority line numbers in `_summary.md.claim_ledger.checked_clean_lines` for `essay-revise` step 5b.

## Downstream-risk example & `_summary.md` conditional schemas (steps 6c, 9)

### Step 6c `Downstream risk:` example
```
### §3 (line 88) — scope: reduce, major
Excerpt: "as noted in the introduction, the 40% figure..."
Comment: The introduction never states a 40% figure — this is either a stale cross-reference or the number itself drifted; re-derive and align both instances.
Downstream risk: cross-reference-dangle — §1's opening paragraph is the referent; fixing only this instance without checking §1 leaves the two out of sync again.
```
Tagged classes: `cross-reference-dangle` (orphaned referent elsewhere in body) and `envelope-breach` (addition pushes body past `target_length` or 500–1500 word envelope), or untagged free text for parallel-defect cases (`anvil/lib/review_schema.py::Finding.downstream_risk`).

### Step 9 conditional `_summary.md` blocks (no-`ran:false` convention)
Omit any inactive block completely:
- **`voice_grounding`** (author tier active): `{ran: true, docs_loaded: [...], exemplars_quoted: <n>}` (+ `missing: [...]`, `corpus_excluded: [{path, reason}, ...]`, `corpus_thin: true, remaining_exemplars: <n>` when applicable).
- **`subject_voice_grounding`** (subject tier active): `{ran: true, subjects: [{name, corpus_files_loaded, voice_doc_loaded, exemplars_quoted, lines_flagged}, ...]}` (+ `missing: [...]` per subject if any).
- **`provenance_back_check`** (corpus tier active): `{ran: true, dirs_resolved: [...], rows_sampled: <n>, major_findings: <n>, blocker_findings: <n>}`.
- **`claim_ledger`** (≥1 row in `provenance.md`): `{ran: true, summary: <claim_ledger::summarize output>, priority_lines: [...], checked_clean_lines: [...]}`.
