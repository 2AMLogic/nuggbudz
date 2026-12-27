---
name: memo-draft
description: Drafter command for the memo skill. Produces a new memo version directory from a brief (or, on revise-from-feedback path, from a prior version + critic siblings).
---

# memo-draft — Drafter

**Role**: drafter.
**Reads**: `<thread>/BRIEF.md` (if present), resolved refs-dir list (`anvil/skills/memo/lib/refs_resolver.py::resolve_refs_dirs(<thread_dir>)` — `<thread>/refs/**` + sibling `<portfolio>/research/**`), optional `<thread>.*.perspective/`.
**Writes**: `<thread>.{N+1}/` (`skeleton.md`, `<thread>.md`, optional `exhibits/`, `_progress.json`).

Reference appendix (load on demand): [references/draft-details.md](../references/draft-details.md) (`.anvil/skills/memo/references/draft-details.md`) — Strongman/PDF refs details, per-doc BRIEF passthrough resolution, and skeleton/ledger background.

## Inputs

- **Thread slug** (positional argument).
- **Brief** (`<thread>/BRIEF.md`): freeform prose + optional YAML frontmatter (`company`, `sector`, `stage`, `check_size`, `recommendation_target`: `invest | pass | conditional | undecided`). If absent, scaffold from `templates/BRIEF.fresh.md.example` or `templates/BRIEF.migration.md.example` — this command does not write a brief on the user's behalf.
- **References** (`resolve_refs_dirs(<thread_dir>)`): `<thread>/refs/**` and sibling `<portfolio>/research/**` (issue #280; per-thread wins on basename collision).
- **Optional `<thread>.0.perspective/` or `<thread>.{N}.perspective/`**: load-bearing if present (`notes.md` + `candidates.md`); opt-in input, non-gating (`anvil/lib/snippets/perspective.md`).
- **Prior version + critic siblings** (rare revise-from-feedback path; `memo-revise` is preferred).

## CLI flags

### `--skeleton-gate` (optional, off by default) — issue #752
Writes `skeleton.md`, sets `phases.skeleton.state = done`, and stops before writing `<thread>.md` so the operator can inspect/edit the seven-sentence claim tree. Re-running `memo-draft <thread>` expands the on-disk `skeleton.md` without overwriting it.

## Outputs

```
<thread>.{N+1}/
  skeleton.md        Recursive claim tree (root claim + per-section claims, authored BEFORE body; #752)
  <thread>.md        Memo body (markdown) — expansion of skeleton.md
  exhibits/          Inline tables, charts, source data referenced from <thread>.md
  _progress.json     Phase state (`draft: done`)
```

Legacy version dirs without `skeleton.md` remain legal `DRAFTED` states.

## Procedure

1. **Discover thread state**: enumerate `<thread>.{N}/` dirs; compute `N+1`.
2. **Resume check**: if `_progress.json` has `draft.state == in_progress`, delete partial `<thread>.md` and re-draft. If `draft.state == done`, exit early (idempotent).
   - **Skeleton-gate resume (issue #752)**: if `phases.skeleton.state == done` AND `skeleton.md` exists AND `<thread>.md` is absent, treat `skeleton.md` as approved substrate (do NOT overwrite) and jump to step 6.
3. **Read inputs**: load `BRIEF.md` and enumerate `resolve_refs_dirs(<thread_dir>)`. Read all text-readable source-of-truth files (`.md`, `.txt`, `.json` per `SKILL.md` §"Source-of-truth materials"); on conflict, **`refs/` document wins** (rewrite claim or flag conflict).
   - **Strongman drafter contract (issue #330)**: read `strongman-against.md` / `strongman-for.md` as authoritative substrate; address or explicitly scope out every named objection and align the thesis with `strongman-for.md` (`references/draft-details.md`).
   - **PDF & non-text refs**: call `anvil/skills/memo/lib/refs_pdf.py::check_pdftotext_available()`; if `True`, read `extract_pdf_text(<path>.pdf)` as authoritative source-of-truth. If `False` or empty, fall back to v0 **presence-only** (`# TODO: verify against <refs-dir-basename>/<file>`). Cite inline as `[refs/<file>]` or `[research/<file>]` (per-thread wins on collision).
   - **Optional perspective context**: load latest `<thread>.*.perspective/notes.md` and `candidates.md` (non-gating; respects brief-vs-refs precedence).
4. **Initialize `_progress.json`**: set `phases.draft.state = in_progress`, `started = <ISO>`, `metadata.iteration = N+1`. Resolve `max_iterations` and `iteration_cap_rationale` via `anvil/skills/memo/lib/project_brief.py::load_project_brief` + `ProjectBrief.document_for_slug(slug)` (default `project_brief.DEFAULT_MAX_ITERATIONS` = 4, `null`; malformed override raises `ValueError`, issue #349). Record `metadata.target_length_resolved` (step 5).
5. **Resolve `target_length` for v{N+1}**: check `target_length_overrides["<N+1>"]` (`"overrides.<N+1>"`) → `target_length` (`"default"`) → none (`"none"`). Normalize `{ words: [W_min, W_max] }` or `{ pages: [P_min, P_max] }` (×600 words/page); write `metadata.target_length_resolved`:
   ```json
   "target_length_resolved": { "min_words": 2000, "max_words": 2800, "source": "overrides.10" }
   ```
   (When `"none"`, write `{"source": "none"}` or omit.) Inject if set: **"Target length: <min>–<max> words (~<min_pages>–<max_pages> pages at 600 words/page). Treat as a soft budget — material that earns its space may exceed; pad-prose that fills space MUST be cut."**
5b. **Resolve `render_engine` (issue #320)**: if set (`weasyprint | xelatex | wkhtmltopdf`), write `metadata.render_engine_requested` (omit if `None`).
5c. **Resolve `latex_header_includes` (issue #347)**: if set, write `metadata.latex_header_includes_resolved` (applied for `xelatex` only).
5d. **Resolve pandoc passthrough knobs (issue #391)**: persist `render_template_requested` (BRIEF-relative verbatim), `render_lua_filters_requested`, `render_metadata_requested` when set.
5e. **Load voice grounding docs (conditional — issue #461)**: invoke `anvil/lib/project_brief/voice.py::resolve_voice_docs(<project_dir>)`. When inactive (no `voice:` block): byte-identical no-op. When active, per `anvil/lib/snippets/voice_grounding.md`: load in order `values → style_guide → vocabulary → corpus exemplars`, choose **3–5 corpus exemplars** matched in voice and topic, record paths in `_progress.json.metadata.voice_exemplars`, and quote corpus passages in self-checks (missing docs do not block).
5f. **Author the skeleton BEFORE the body (issue #752)**: write `skeleton.md` from `templates/skeleton.md.template` with (1) a one-sentence **root claim**, (2) **one claim per planned section** (recursive sub-claims allowed), and (3) the **plain-language constraint** (`anvil/lib/snippets/plain_language.md`: outsider-parseable or defined inline). Record `phases.skeleton.state = done`. If `--skeleton-gate` is set, stop and print the skeleton path; otherwise continue to step 6.
6. **Draft the memo**: produce `<thread>.md` as an expansion of `skeleton.md` (add any newly discovered load-bearing claim to `skeleton.md` first) with Header, Executive summary (3–5 sentences), Thesis, Evidence, Risks, Market & competitive framing, Financial reasoning (`exhibits/`), and Recommendation.
   - **Citation-hook contract** (dim 3): every named author-year citation and specific load-bearing quantitative claim (dollar amount, percentage, date, multiplier) MUST carry (a) an **inline footnote**, (b) a thread-level `<thread>/refs/<key>.md` stub (`# TODO: source for <claim>`, see `SKILL.md` §"Citation stubs"), or (c) an in-prose **hedge** ("reportedly", "estimated", "~"). When ≥3 claims share a provenance status, use the **label-once-then-ledger** pattern (`exhibits/` table with `Status` column + single body-level pointer; `references/draft-details.md`).
   - **Evidence-grade rendering convention (issue #751)**: internal provenance tags (`[SOLID]`, `[DERIVED]`, `[ESTIMATE from SOLID inputs]`, `[MEDIUM]`) stay in `BRIEF.md` § `Sources`, an exhibit ledger (`Exhibit-D`), or `refs/<key>.md` stubs — NEVER in body prose (see `rubric.md` §"Dim 8 — voice-grounding calibration" §"Grade-tag leakage (issue #751)"). Render in prose with an **in-prose hedge** proportional to grade (drop instructions like `verify before treating as load-bearing`):
     - Before: `...computed at 23.5% more expensive per solved task (\`[ESTIMATE from SOLID inputs]\`, from an API price and accuracy table...)` → After: `...computed at 23.5% more expensive per solved task, from an API price and accuracy table...`
     - Before: `Applied Compute reportedly raised $80M led by Kleiner Perkins ... (\`[MEDIUM: vendor research post, not a funding primary; verify before treating as load-bearing]\`)` → After: `Applied Compute reportedly raised $80M led by Kleiner Perkins ... (see Sources: vendor research post, not a funding primary)`
   - **Source-of-truth refs**: inline `[refs/<file>]` or `[research/<file>]` pointers are honored as footnotes (`rubric.md` §"Refs back-check (dim 3)").
7. **Create exhibits**: inline `.md`/`.csv` tables under `exhibits/` (image generation belongs to `memo-figures`).
8. **Update `_progress.json`**: `phases.draft.state = done`, `completed = <ISO>`.
9. **Report**: print version dir path, word count (against `target_length` if set), or `--skeleton-gate` stop message.
9.5. **Render the body to PDF (non-blocking — YOU run `memo-render` CLI)**:
     `python3 .anvil/skills/memo/lib/render_phase.py <thread>.{N}/` (or `uv run --project .anvil python .anvil/skills/memo/lib/render_phase.py <thread>.{N}/`).
     Canonical execution path (`commands/memo-render.md`): runs `render_gate.gate(kind="memo", ...)` and renders `<thread>.md` → `<thread>.pdf`. Exits 0 on every failure mode (missing renderer/gate findings never abort `memo-draft`; render is a sub-step of `DRAFTED`, not a new state).
9.6. **Update the `.latest` convenience symlinks via `latest_phase.py` (YOU run this)**:
     `python3 .anvil/skills/memo/lib/latest_phase.py <thread-dir>` (or via `uv run --project .anvil`). Delegates to `anvil.lib.latest_resolution.update_latest_symlinks()`; preserves operator pins, repairs dangling links, exits 0 on all failure modes (`references/draft-details.md`).

## Voice and style overrides

Load `.anvil/skills/memo/voice.md` if present; when project BRIEF `voice:` docs are also active, load both (BRIEF persona docs win on conflict).

## Idempotence and resumability

Completed draft (`draft.state == done` AND non-empty `<thread>.md`) is never overwritten; crashed drafts re-run after clearing partial output.

## `_progress.json` snippet

Per `anvil/lib/snippets/progress.md` and `timestamp.md` (shallow merge; `phases.skeleton` optional for pre-#752 compat; `metadata.voice_exemplars` omitted when inactive):

```json
{
  "version": 1,
  "thread": "<slug>",
  "phases": {
    "skeleton": { "state": "done", "started": "<ISO>", "completed": "<ISO>" },
    "draft": { "state": "done", "started": "<ISO>", "completed": "<ISO>" }
  },
  "metadata": {
    "iteration": <N>,
    "max_iterations": 4,
    "iteration_cap_rationale": null,
    "target_length_resolved": { "min_words": 1800, "max_words": 2400, "source": "default" }
  }
}
```

## Git sync (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in an installed consumer repo): if `.anvil/config.json` exists and `git.commit_per_phase` is `true`, end this phase: stage only the dirs this phase wrote, commit as `anvil(<skill>/<phase>): <thread>.{N} [<state>]`, push if `git.push` is `true`. Git failures warn and continue — never fail the phase. When the config or knob is absent, skip this step entirely (default off).

This phase's specifics:
- **Ordering**: after `_progress.json` records `phases.draft.state = done` (step 8) and optional step 9.5 render completes.
- **Staging target**: ONLY `<thread>.{N+1}/`.
- **Commit**: `anvil(memo/draft): <thread>.{N+1} [DRAFTED]`.
