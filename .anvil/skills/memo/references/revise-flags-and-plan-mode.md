# memo-revise — Flags & Plan-Then-Apply Reference Details

Extended rationale, edge-case walkthroughs, composition matrices, and audit-trail contracts for [memo-revise.md](../commands/memo-revise.md).

## `--scope <level>` & `--polish` compositions

- **Why `important` is the default (#241)**: addressing every `minor` and `nit` item on every cycle drives document bloat. Under `--scope important` (default), `minor` and `nit` items are explicitly deferred into `changelog.md`'s `Deferred to next iteration (scope: important)` table so subsequent `memo-review` passes can re-surface persistent items alongside Dim 9 *Rhetorical economy*.
- **Invariants at all `--scope` levels**: critical flags, sub-threshold dimension lifts (`≥35/44` gate), and prior-pass convictions ledger entries (`declined`, `addressed (judgment-held)`) are ALWAYS in scope regardless of `--scope`.
- **Degenerate `--polish "<reason>" --scope critical-only`**: `--polish` implies `advance: true` with 0 critical flags, while `--scope critical-only` drops everything except critical flags. The reviser emits a warning, carries `<thread>.md` over unchanged to `<thread>.{N+1}/`, writes `metadata.revision_mode = "polish"` and `metadata.scope = "critical-only"`, and logs all prior `comments.md` notes under `Deferred to next iteration (scope: critical-only)`.

## `--override-no-go "<reason>"` (#559) & `--reject "<reason>"` (#754)

- **`--override-no-go "<reason>"`**: bypasses ONLY step 4's NO-GO refusal (`parse_memo_verdict_no_go`); step 3 (iteration cap) and step 1 (fresh review check) still apply. Per-version (not sticky — a resurrected version can re-earn `Verdict: NO-GO`). Mutually exclusive with `--polish` and `--reject`.
- **`--reject "<reason>"`**: reopens an `advance: true` + 0-critical `READY` version for a **full substantive revision** (unlike `--polish`, which is scoped to line-level nits). Requires a non-empty reason stored verbatim in `_progress.json.metadata.reject_reason` and ranked #1 above all critic findings. Mutually exclusive with `--polish` and `--override-no-go`.
- **Audit trail**: the next `memo-review` pass notes an `operator_reject` reopening in its `findings.md` header (`commands/memo-review.md` step 9c) with zero scoring bias.

## Plan-then-apply mode (`--plan` / `--apply`, #243)

Use `--plan` / `--apply` for close-to-terminal revisions (`N` near `max_iterations`), strong unencoded operator intent, or `--polish --plan` previews.

- **Plan sibling shape (`<thread>.{N+1}.plan/`)**: contains `plan.md` (`templates/plan.md.template`), `_meta.json` (`scorecard_kind: "planner"`), and `_progress.json` (`phases.plan.state = "done"`, `metadata.critic_siblings_at_plan_time`, `metadata.original_plan_row_ids`). Critic-sibling-shaped (does NOT contain `<thread>.md` and does NOT advance thread state to `REVISED`).
- **Staged-sidecar atomicity (#350, #376, #645)**:
  - Python driver: `anvil/lib/sidecar.py::staged_sidecar(final_dir=<thread>.{N+1}.plan, required_files=["plan.md", "_meta.json", "_progress.json"])` + `cleanup_one_staging(<thread>.{N+1}.plan)` on startup.
  - Agent/shell CLI shim: `python -m anvil.lib.sidecar` (or `uv run --project .anvil python -m anvil.lib.sidecar`) `cleanup` / `stage` / `commit --required plan.md,_meta.json,_progress.json`.
  - Manual fallback (when `python`/`uv` unavailable): `rm -rf` stale `.tmp`, write all files into `.<thread>.{N+1}.plan.tmp/` (`_progress.json` last), verify file count via `ls -1`, `mv` atomically, and record `"atomicity_fallback": "manual-mv"` in `_meta.json`.
- **`plan.md` format & per-item rejection**:
  - Header table (thread slug, version paths, source verdict/44, ISO timestamp, `Revision mode`, verbatim operator reason if `polish`/`operator_reject`).
  - Planned edits table (`ID`, `Source`, `Priority`, `Insertion site`, `Summary`, `Words Δ`, `Dim Δ`, `Mode` in `added`/`restructured`/`removed`/`moved-to-exhibit`).
  - Aggregate footer table (`Items planned`, `Items by priority`, total `Words Δ`, projected word count, target window, `Target-length flag`).
  - **Rejecting items in `plan.md`**: append `<!-- declined: <reason> -->` on the row, delete the row (`Resolution: declined — removed from plan`, matched via `original_plan_row_ids`), or set `Priority` to `declined` + `[declined: <reason>]` in `Summary`. Reason flows verbatim into `changelog.md`.
- **Apply-side staleness guards**: refuses untouched if (1) plan missing, (2) `verdict.md` mtime > `plan.md` mtime, (3) new `<thread>.{N}.<critic>/` sibling exists not in `critic_siblings_at_plan_time`, (4) `plan.md` age > `plan_max_age_days` (default 7), or (5) `<thread>.{N+1}/<thread>.md` already exists.
