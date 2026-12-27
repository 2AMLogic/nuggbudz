# memo-revise — BRIEF Knobs, Changelog Shapes & `_progress.json` Schemas

Detailed input propagation rules, `changelog.md` formatting examples, render/latest CLI notes, and `_progress.json` metadata contracts for [memo-revise.md](../commands/memo-revise.md).

## BRIEF.md document-entry propagation (step 6 → step 5)

When reading `<project>/BRIEF.md`'s matching `documents:` entry via `anvil/skills/memo/lib/project_brief.py::load_project_brief` + `ProjectBrief.document_for_slug(slug)`, `memo-revise` re-resolves and persists per-version settings into `<thread>.{N+1}/_progress.json.metadata`:

- **`target_length` & `target_length_overrides`**: resolves in order `target_length_overrides["<N+1>"]` (`source: "overrides.<N+1>"`) → `target_length` (`"default"`) → unset (`{"source": "none"}` or omitted); `pages` converts at 600 words/page.
- **`render_engine` (#320)**: when set (`"weasyprint"`, `"xelatex"`, `"wkhtmltopdf"`), writes `metadata.render_engine_requested`.
- **`latex_header_includes` (#347)**: writes `metadata.latex_header_includes_resolved` (applied as pandoc `--include-in-header` only when `xelatex` runs; silently skipped with record in `render_gate.reasons` for HTML engines).
- **Pandoc passthrough (#391)**: persists `render_template_requested`, `render_lua_filters_requested`, and `render_metadata_requested` (preserving unexpanded `{N}` placeholders so each version re-stamps cleanly). Absent fields are omitted.
- **Per-revision directives**: merges `<thread>/REVISION_DIRECTIVE.md` and `<thread>/_directives/v{N+1}.md` (newer wins on conflict; never bypasses critical flags, `--scope`, or `≥35/44`). Overrides over critic comments log as `Resolution: <mode> — <change> — per directive (overrides <critic> note: <one-line summary>)`.
- **Voice grounding (#461)**: when `voice:` is declared in `<project>/BRIEF.md`, calls `anvil/lib/project_brief/voice.py::resolve_voice_docs(<project_dir>)` and preserves reviewer-praised voice signatures (`anvil/lib/snippets/voice_grounding.md`).

## `changelog.md` structure & stacking order (step 9)

Sections stack in strict top-to-bottom order:

1. **Net-delta header (#748)** (audit-trail only):
   ```
   words: 3417 → 3597 (+180)
   bold spans: 122 → 136 (+14)
   ```
2. **Skeleton-diff blockquote (#752)**: `> Skeleton diff: ...` (or `none (line-level revision; skeleton carried over).` / `reconstructed from prior body (legacy thread had no skeleton.md).`).
3. **Polish-pass OR Operator-reject blockquote** (mutually exclusive):
   - Polish: `> Polish pass — revision_mode: polish. Operator reason: <verbatim reason>.`
   - Reject: `> Operator reject — revision_mode: operator_reject. Operator reason: <verbatim reason>.` (plus first table row `Source: operator (--reject)`).
4. **Directive-consumed blockquote** (if a directive file was read): `> Consumed REVISION_DIRECTIVE.md ...`.
5. **Review-supplied citation correction note (#749)** (when verification found a wrong source/location in a critic lead): `> Corrected review-supplied anchor: ...`.
6. **Resolutions table**: every changed row begins with a mode tag (`added`, `restructured`, `removed`, `moved-to-exhibit`) — e.g. `Resolution: removed — ...`, `Resolution: declined — <reason>`, or `Resolution: addressed (judgment-held) — <mode> — <judgment>`. Pending markers log as `Resolution: pending — <source> not yet resolved; marker carried forward`.
7. **Deferred table** (required under `--scope important` and `--scope critical-only`, even when empty; omitted under `--scope all`):
   `## Deferred to next iteration (scope: important)`

## `render_phase.py` & `latest_phase.py` execution notes (steps 9.7 & 9.8)

- **Render (step 9.7, #190 / #472)**: run `python3 .anvil/skills/memo/lib/render_phase.py <thread>.{N+1}/` (or `anvil/skills/memo/lib/render_phase.py` in-repo / `uv run --project .anvil ...`). Exits 0 on missing toolchains (`phases.render.state = "failed"`, `reason = "renderer_unavailable"`), never blocking `REVISED` (render is a sub-step of `REVISED`, not a new state).
- **Latest symlinks (step 9.8, #288 / #473)**: run `python3 .anvil/skills/memo/lib/latest_phase.py <thread-dir>`, delegating to `anvil.lib.latest_resolution.update_latest_symlinks()`. Never hand-roll `ln -sfn`, never read `.latest` for input discovery, and preserve intentional non-highest pins (`--force` overrides).

## `_progress.json` metadata contracts

- **`version: 1`**, `thread`, `phases.revise` (`state`, `started`, `completed`), `phases.skeleton.state = "done"`.
- **`metadata` keys**: `iteration`, `max_iterations`, `iteration_cap_rationale` (`null` if no override), `revised_from` (`<N>`), `scope` (`"critical-only"|"important"|"all"`, audit-trail only — never read by reviewer), `target_length_resolved`, `revision_mode` (`"normal"|"polish"|"operator_reject"|"plan_then_apply"|"polish_plan_then_apply"|"operator_reject_plan_then_apply"`), `revise_force_reason`, `reject_reason`, `no_go_overridden`, `no_go_override_reason`. All audit-trail fields preserve via shallow-merge (`anvil/lib/snippets/progress.md`) and use ISO-8601 UTC timestamps (`anvil/lib/snippets/timestamp.md`).
- **Plan sibling `_progress.json`**: sets `for_version: <N>`, `phases.plan`, `metadata.critic_siblings_at_plan_time`, and `metadata.original_plan_row_ids`.
