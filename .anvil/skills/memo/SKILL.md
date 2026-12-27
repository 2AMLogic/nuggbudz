---
name: memo
description: Draft, review, and revise investment memos and internal analytical documents using the standard anvil lifecycle.
domain: memo
type: skill
user-invocable: false
---

# anvil:memo — Investment memos and internal documents

The `memo` skill produces investment memos and analytical documents through the canonical lifecycle: `draft → review → revise → figures`.

Reference appendices (load on demand):
- [references/skill-architecture.md](references/skill-architecture.md) (`.anvil/skills/memo/references/skill-architecture.md`) — Strongman/red-team/comprehension layers, back-check triangle, `project_brief` schema & overlays, `.latest` resolution, and `NO-GO` terminal details.
- [references/skill-overrides-and-render.md](references/skill-overrides-and-render.md) (`.anvil/skills/memo/references/skill-overrides-and-render.md`) — Paired iteration-cap contract, `--polish`/`--reject`/`--plan`/`--apply` details, range rules, rendering/lint internals, and canary `rubric_overrides` examples.

## Artifact contract

Threads live inside a **project root** carrying a project-level `BRIEF.md` (`documents:` list, #295/#296). Inside `<thread>.{N}/`, the body markdown **echoes the slug** (`<thread>.md`):

```
<project>/                 Project root (project BRIEF.md)
  BRIEF.md                 Frontmatter `documents:` list + prose
  research/                Optional shared evidence pool (#281)
  <thread>/                Thread directory
    refs/                  Reference material + drafter-written citation stubs (§Citation stubs)
    <thread>.0.perspective/  Optional pre-draft external-substrate sibling (read-only)
      notes.md               Narrative synthesis: comparable / market positioning + gaps
      candidates.md          Structured candidates with source URLs
      _meta.json             { critic: perspective, scorecard_kind: human-verdict, search_params }
      _progress.json         Phase state (phase: perspective)
    <thread>.1/              First drafted version (immutable once done)
      skeleton.md            Recursive claim tree (#752); authored before body (absent on pre-#752 legal)
      <thread>.md            Memo body (echoes thread slug per #295); expansion of skeleton.md
      exhibits/              Inline exhibits
      _progress.json         Phase state
      changelog.md           (revisions only) Maps prior critic notes to changes
    <thread>.1.review/       Reviewer output (`verdict.md`, `scoring.md`, `comments.md`, `_meta.json`, `_progress.json`)
    <thread>.1.audit/        Optional fact-check auditor
    <thread>.1.critic/       Optional substantive critic
    <thread>.1.redteam/      Optional independent adversarial critic (#560: `_review.json`, `objections.md`, `calibration.md`)
    <thread>.1.comprehension/ Optional cold-reader comprehension critic (#753: `answers.md`, `verdicts.md`, `comments.md`, `_review.json`)
    <thread>.2.plan/         Optional `--plan` preview (`plan.md`, `_meta.json`, `_progress.json`)
    <thread>.2/              Revised version
    ...
    <thread>.{N}/            Terminal version (`READY`)
```

Versioned dirs and critic siblings are **immutable once `_progress.json` records `done`**.

### Skeleton-first drafting (issue #752)
Every `<thread>.{N}/` carries `skeleton.md` alongside `<thread>.md`: a recursive claim tree with a one-sentence **root claim**, **section claims** (never topics), and a **plain-language constraint** (domain-literate outsider parseable or defined inline). Wired across `memo-draft` step 5f (`--skeleton-gate`), `memo-revise` step 8, and `memo-review` step 4e. Sub-step of `DRAFTED`, not a new state; pre-#752 dirs without `skeleton.md` remain legal (`ran: false`).

### Citation stubs
Drafters may write thread-level `<thread>/refs/<key>.md` stubs (`# TODO: source for <claim>`) so stubs survive across versions (`memo-draft` step 6, `rubric.md` §"Citation hooks (dim 3)").

### Source-of-truth materials
`<thread>/refs/` coexists with citation stubs, disambiguated by filename + extension: `cv.pdf`/`cv.md`, `transcript-*.md`, `filing-*.pdf`, `paper-*.pdf`, `email-*.md`, `image-*.{png,jpg}`, `prior/<vN>.{pdf,md}`, `strongman-for.md`, `strongman-against.md` (scoped per thesis in `refs/<topic>/` or `research/<topic>-analysis/`). Text-readable files (`.md`, `.txt`, `.json`) are read directly; PDFs extract text when `pdftotext` is available (`refs_pdf.py`, #167) and otherwise degrade to **presence-only** signals (`_summary.md.lint.refs_pdf_extraction`). Portfolio-level `<portfolio>/research/` (#280) is resolved via `resolve_refs_dirs` (per-thread wins on collision).
- **Independence layer (#560, #913)**: `memo-redteam` generates objections without reading `strongman-against.md` (`DEFEATED` / `SURVIVES` / `UNENGAGED`) and always emits `calibration.md` (`strongman-crosscheck` mode or `self-derived` mode when `strongman-against.md` is absent).
- **Comprehension layer (#753)**: `memo-comprehension` blind-reads body + `exhibits/` (`CLEAR` / `GARBLED` / `MISSING` / `HONEST-GAP`), non-gating.
See `commands/memo-draft.md` step 3, `commands/memo-review.md` step 5, and `rubric.md` §"Refs back-check (dim 3)".

### Per-revision directives
Opt-in advisory prose at `<thread>/REVISION_DIRECTIVE.md` or `<thread>/_directives/v<N>.md`, consumed by `memo-revise` step 6 and noted in `changelog.md` header (`> Consumed ...`). Never bypasses critical flags or `≥35/44`.

### Critics → reviser: scope tagging on `comments.md`
Per `rubric.md` §"Scope tagging (comments.md)" and `commands/memo-review.md` step 8, every `comments.md` item carries `scope: preserve | expand | reduce` (dim 9 anti-pattern instances echo as `scope: reduce`, tracked in `_summary.md.scope_distribution`).

### Summary-detail consistency back-check
`memo-review` step 4e checks summary ↔ detail (`MATCH` / `ABSENT` / `CONTRADICTED` / `DIVERGENT`; critical `CONTRADICTED` raises `Summary-detail consistency: CONTRADICTED`) plus the skeleton↔section derivation leg (#752) (`rubric.md` §"Summary-detail consistency").

### Cross-thread citation back-check
`memo-review` step 4f verifies citations to sibling threads (`ANCHOR-FOUND` / `ANCHOR-MISSING-BUT-THREAD-PRESENT` / `ANCHOR-CONTRADICTED` / `THREAD-NOT-FOUND`; critical `ANCHOR-CONTRADICTED` raises `Cross-thread cite: ANCHOR-CONTRADICTED`, `rubric.md` §"Cross-thread citation back-check (dim 3)").

### Project root
One layout (`project_discovery.py`, #295): `<project>/BRIEF.md` lists `documents:` (`slug`, `artifact_type`, `target_length`, `target_length_overrides`, `rubric_overrides`), optional `audience:`, `hard_rules:`, `quarantine:` (#914). Strict parser: `anvil/skills/memo/lib/project_brief.py::load_project_brief` / `load_project_brief_strict` (`references/skill-architecture.md`).

### Artifact-type rubric overlays
`anvil/skills/memo/lib/rubric_overlays.py::select_overlay_for_thread(<thread_dir>)` resolves consumer `.anvil/skills/memo/rubric_overlays/<type>.json` then shipped overlays (`investment-memo` is identity; non-memo `SKILL_IDENTITY_ARTIFACT_TYPES` fail loudly with `OverlayLoadError`). Composition: base `/44` → artifact-type overlay → per-doc `rubric_overrides`.

### `.latest` convenience symlinks (framework-maintained by default, consumer-pinnable)
`memo-draft` (9.6), `memo-revise` (9.8), and `memo-review` (12.5) end by invoking `anvil/skills/memo/lib/latest_phase.py <thread-dir>` → `anvil.lib.latest_resolution.update_latest_symlinks()` (`anvil/lib/snippets/version_layout.md`). Operator pins are preserved (`--force` overrides). Read-side commands (`memo-revise` does not follow `.latest`; `memo-review` and the portfolio orchestrator enumerate digit-N directories only) are unchanged (`anvil/lib/snippets/thread_state.md`).

### Canonical `.latest` resolution
Callers dereferencing `<slug>.latest` use `anvil/skills/memo/lib/latest_resolution.py::resolve_latest(thread_dir, slug)` (non-throwing; symlink > real dir > highest `N` > `None`).

## State machine

```
EMPTY → DRAFTED → REVIEWED → REVISED → … → READY
        ↑                 ↘ NO-GO (terminal; operator override required — issue #559)
        |                                  ↘ AUDITED  (optional, via auditor critic sibling)
        (optional .0.perspective/ may exist before DRAFTED; non-gating)
```

Plan siblings do not advance the thread to `REVISED` or gate state (both `<thread>.{N+1}.plan/` and `<thread>.{N}.perspective/` are non-gating — `anvil/lib/snippets/perspective.md`).

| State | Evidence |
|---|---|
| `EMPTY` | No `<thread>.{N}/` directories exist |
| `DRAFTED` | Latest `<thread>.{N}/<thread>.md` exists with `_progress.json.draft == done`; no sibling review at `N` (`skeleton.md` optional) |
| `REVIEWED` | `<thread>.{N}.review/verdict.md` exists for latest `N` |
| `REVISED` | `<thread>.{N+1}/` exists after `<thread>.{N}.review/` |
| `READY` | Latest `<thread>.{N}.review/verdict.md` records `advance: true` AND a total at or above the advance threshold (the cutoff `verdict.md` states, else its `_meta.json` `advance_threshold`, else 35) AND zero unresolved critical flags |
| `NO-GO` | Latest `<thread>.{N}.review/verdict.md` records `**Verdict**: NO-GO` AND no `<thread>.{N+1}/` exists |
| `AUDITED` | `<thread>.{N}.audit/` exists alongside a `READY` version |

**Thresholds**: **≥35/44** advances; **<35/44** requires revision; any critical flag (including `redteam_survives` / `redteam_unengaged`) blocks.

### NO-GO terminal state
Thesis-failure terminal sink (#559) emitted at `memo-review` step 7 (`_classify_no_go_eligibility` at `iteration >= max_iterations - 1` on load-bearing `redteam_survives`, `Strongman: NOT_ADDRESSED`, or `Summary-detail consistency: CONTRADICTED`). Writes `**Verdict**: NO-GO` in `verdict.md` and `termination_reason: "NO_GO"` + `metadata.kill_rationale` in `_progress.json`. Resurrect via `memo-revise <thread> --override-no-go "<reason>"` (`metadata.no_go_overridden = true`, `references/skill-architecture.md`).

### Per-document override contract
Default `max_iterations: 4` (exceeding marks `BLOCKED`). Paired override on `BRIEF.md` (`max_iterations >= 4` + non-empty `iteration_cap_rationale`) is **strictly validated** (`_validate_max_iterations`, `_validate_paired_iteration_cap_override` → `ValueError` on mismatch/malformed), sticky-raise until BRIEF edited, mirrored to `_progress.json.metadata`, and quoted verbatim in `memo-revise`'s `BLOCKED notice` (mirrors deck's `.anvil.json` precedent; `references/skill-overrides-and-render.md`).

### Operator-initiated polish passes
`memo-revise <thread> --polish "<reason>"` (#201) bypasses step 4 (`advance == true` refusal) only for single-pass nit/justification polish (`metadata.revision_mode = "polish"`, `metadata.revise_force_reason = "<verbatim>"`). Empty/whitespace reason rejected; reviewer does not read `revision_mode` (audit-trail-only, not scored, not gating).

### Operator rejection of an advancing version
`memo-revise <thread> --reject "<reason>"` (#754) bypasses `advance:true` refusal with the full revision-plan contract (`metadata.revision_mode = "operator_reject"`, `metadata.reject_reason = "<verbatim>"`; mutually exclusive with `--polish` and `--override-no-go`; audit-trail-only). Next `memo-review` step 9c emits `## Operator rejection` in `findings.md` (observational only).

### Operator-confirmable change-set preview
`memo-revise <thread> --plan` writes `<thread>.{N+1}.plan/plan.md` (`templates/plan.md.template` with a proposed resolution mode per item — `Mode`: `added`/`restructured`/`removed`/`moved-to-exhibit`, #748); operator may decline rows in place before `memo-revise <thread> --apply` commits `<thread>.{N+1}/` + `changelog.md` net-delta header (composes with `--polish` → `"polish_plan_then_apply"`; audit-trail-only). Plan siblings never advance state and are not read by `memo-review` (`references/skill-overrides-and-render.md`).

## Length targets

Declared on `BRIEF.md` `documents:` via `target_length` (the per-doc default range) and `target_length_overrides` (`"N": { words: [min, max] }` or `{ pages: [min, max] }`; `pages` converts at **600 words/page**; `slides` is `deck`/`slides`-only). Both flat `target_length` (`words` / `pages`) and per-version override shapes share the `{ `words` | `pages` }` schema; resolution order (`"overrides.<N>"` → `"default"` → `"none"`, no target when absent) is written to `_progress.json.metadata.target_length_resolved` with `source` by `memo-draft` / `memo-revise` and read by `memo-review` (dim 7). Render-gate `words_per_page` override note in `references/skill-overrides-and-render.md`.

## Rendering

Optional, non-blocking sub-step of `DRAFTED` and `REVISED` (not a new state — absence of `phases.render` is legal). Body `<thread>.md` is source of truth; `<thread>.pdf` is generated by `memo-render` (`render_phase.py` CLI in `memo-draft` 9.5 and `memo-revise` 9.7, running 6-dim `render_gate.gate(kind="memo", ...)` and optional `ai_byline:` #941) and never hand-edited.

## Command dispatch

| Command | Role | Reads | Writes |
|---|---|---|---|
| `memo` | portfolio orchestrator | `<thread>.*` dirs | (none; reports state + next command) |
| `memo-perspective <thread>` | substrate critic (optional) | `BRIEF.md`, `refs/**`, latest `<thread>.md` | `<thread>.0.perspective/` or `.{N}.perspective/` (+ `<thread>/refs/<key>.md` stubs) |
| `memo-draft <thread>` | drafter | `BRIEF.md`, `refs/**`, `.0.perspective/` | `<thread>.1/` |
| `memo-review <thread>` | reviewer | latest `<thread>.{N}/` | `<thread>.{N}.review/` |
| `memo-redteam <thread>` | adversarial critic (optional) | `<thread>.{N}/<thread>.md`, `refs/` | `<thread>.{N}.redteam/` |
| `memo-comprehension <thread>` | cold-reader critic (optional) | `<thread>.{N}/<thread>.md`, `exhibits/` | `<thread>.{N}.comprehension/` |
| `memo-revise <thread> [--polish "<reason>"\|--reject "<reason>"] [--plan\|--apply]` | reviser | `<thread>.{N}/` + all `.{N}.*/` (or `.{N+1}.plan/`) | `<thread>.{N+1}/` + `changelog.md` (or `.{N+1}.plan/plan.md`) |
| `memo-render <thread>` | PDF renderer (optional, non-blocking) | `<thread>.{N}/<thread>.md`, `target_length_resolved` | `<thread>.{N}/<thread>.pdf`, `phases.render`, `render_gate` |
| `memo-figures <thread>` | figurer | `<thread>.{N}/<thread>.md` | `<thread>.{N}/exhibits/` |
| `memo-migrate-refs <thread>` | refs/ seeder | `<thread>/BRIEF.md` §Sources | `<thread>/refs/<key>.md` stubs |

`memo-revise` flags: `memo-revise <thread> [--polish "<reason>"|--reject "<reason>"] [--plan|--apply]` (see `commands/memo-revise.md`).

## Progress tracking

Per `anvil/lib/snippets/progress.md` and `scorecard_kind.md` (version dirs omit `for_version`; critic siblings include `for_version`; `memo-review` requires `_meta.json` `"scorecard_kind": "human-verdict"`):

```json
{
  "version": 1,
  "thread": "<thread>",
  "phases": {
    "draft":   { "state": "done", "started": "2026-05-28T14:00:00Z", "completed": "2026-05-28T14:12:00Z" },
    "figures": { "state": "in_progress", "started": "2026-05-28T14:15:00Z" }
  },
  "metadata": { "iteration": 1, "max_iterations": 4 }
}
```

## Git sync hook (opt-in, off by default)

Per `anvil/lib/snippets/git_sync.md` (`.anvil/anvil/lib/snippets/git_sync.md` in installed repos): when `.anvil/config.json` sets `git.commit_per_phase: true`, all 12 write-bearing memo commands commit `anvil(memo/<phase>): <thread>.{N} [<state>]` (read-only `memo` exempt). Default off.

## Rubric

See `rubric.md` for the 9-dimension /44 schema, ≥35 advance threshold, and critical-flag short-circuit policy.

## Skill-specific phases

**None.** Exact lifecycle is `draft → review → revise → figures`. Convenience `.latest` symlinks (`memo.latest` → `<thread>.{N}/`, per `anvil/lib/snippets/version_layout.md`) are framework-maintained via `latest_phase.py`, while `memo-review` / `memo-revise` never dereference `.latest` (they enumerate digit-N dirs).

## Pre-flight lints (review-phase)

`memo-review` step 4b runs `memo_image_refs_exist` (`anvil/skills/memo/lib/memo_image_refs.py`, `<!-- anvil-lint-disable: memo_image_refs_exist -->`; errors force `advance: false` and emit `_summary.md.lint.memo_image_refs`); `memo-render` also runs advisory `memo_image_dimensions` (`anvil/lib/render_gate/`, warning-only, `<!-- anvil-lint-disable: memo_image_dimensions -->`).

## Defaults and overrides

Override via `.anvil/skills/memo/`: `voice.md`, `rubric.overrides.md`, `templates/BRIEF.fresh.md.example`, `templates/BRIEF.migration.md.example`, and `templates/BRIEF.rubric-overrides.md.example`.

### Voice grounding (project BRIEF `voice:` block — issue #461)
Optional top-level `voice:` key in `<project>/BRIEF.md` (`style_guide`, `vocabulary`, `values`, `corpus`) per `anvil/lib/snippets/voice_grounding.md` (project-root first, then `.anvil/` consumer-root). Wired into `memo-draft` step 5e (`voice_exemplars`), `memo-review` step 4l + dim 8 (triggered suffix, `_summary.md.voice_grounding`, anti-stance critical flag), and `memo-revise` step 6. Missing files surface as `major` findings; absent `voice:` block is byte-identical to pre-#461.

## Rubric overrides and non-investment-memo shapes

Use structured `documents[].rubric_overrides:` (`memo_subtype`, `dim_N_calibration`, `target_length`, `unknown_keys`) on `<project>/BRIEF.md` (recommended; see `templates/BRIEF.rubric-overrides.md.example` for `synthesis-brief` and `feedback-memo` examples) or legacy `BRIEF.md` "Critical reviewer guidance" prose (Option A fallback; structured config wins when both exist — `commands/memo-review.md` §"Reader dispatch order"). See `references/skill-overrides-and-render.md`.
