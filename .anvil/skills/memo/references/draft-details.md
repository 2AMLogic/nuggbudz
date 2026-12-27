# memo-draft — Reference Details

Extended rationale and detailed contract notes for `memo-draft`. The primary execution procedure lives in [commands/memo-draft.md](../commands/memo-draft.md).

## Strongman & source-of-truth details (step 3, issues #280, #330)

- **Resolved refs-dir list (`resolve_refs_dirs`)**: returns `[<thread>/refs/]` for single-thread layouts or `[<thread>/refs/, <portfolio>/research/]` when a sibling `<portfolio>/research/` pool exists. Per-thread basename wins on collision; on claim conflict, **`refs/` wins**.
- **`strongman-against.md` / `strongman-for.md`**: read as authoritative substrate; cite inline as `[refs/strongman-against.md]` or `[research/<topic>-analysis/strongman-against.md]`. Every named objection in `strongman-against.md` must be either directly addressed on its merits or explicitly scoped out of the memo's claim set (the reviewer classifies each at `memo-review` step 4g as `ADDRESSED` / `PARTIALLY_ADDRESSED` / `NOT_ADDRESSED`). Align the thesis with `strongman-for.md` for dim 2 calibration.
- **PDF refs (`refs_pdf.py`)**: when `check_pdftotext_available()` is `True`, extract text via `extract_pdf_text(<path>.pdf)` across both `<thread>/refs/*.pdf` and `<portfolio>/research/*.pdf`. If `False` or empty (scanned PDF), fall back to v0 presence-only handling (`# TODO: verify against <refs-dir-basename>/<file>`).

## Per-document BRIEF knob resolution details (steps 4–5d)

- **Iteration cap (`project_brief.py::load_project_brief` + `document_for_slug`)**: paired override (`max_iterations >= 4` + non-empty `iteration_cap_rationale`) sets both in `_progress.json.metadata`; `None` on missing BRIEF falls back to `DEFAULT_MAX_ITERATIONS` (`4`) + `null`; malformed override raises `ValueError` (never degrades silently).
- **`target_length_resolved` (step 5)**: checks `target_length_overrides["<N+1>"]` (`"overrides.<N+1>"`) → `target_length` (`"default"`) → none (`"none"`). Converts `{ pages: [P_min, P_max] }` at 600 words/page.
- **`render_engine_requested` (step 5b, #320)**: `weasyprint | xelatex | wkhtmltopdf` (read by `render_phase.py` / `render_gate.gate`).
- **`latex_header_includes_resolved` (step 5c, #347)**: passed as `--include-in-header` only when `xelatex` runs (silently skipped + recorded on HTML engines).
- **Pandoc passthrough trio (step 5d, #391)**: `render_template_requested` (BRIEF-relative verbatim; applied when extension matches engine `.tex`/`.latex` vs `.html`/`.htm`), `render_lua_filters_requested`, `render_metadata_requested` (unexpanded `{N}`). Re-resolved on each draft/revise pass.

## Skeleton-first & citation-hook details (steps 5f–6)

- **`--skeleton-gate` (#752)**: stops after writing `skeleton.md` and `phases.skeleton.state = done`. On re-run, step 2 sees `phases.skeleton.state == done` + `skeleton.md` present without `<thread>.md`, treats the possibly operator-edited `skeleton.md` as approved substrate, and expands step 6 without rewriting `skeleton.md`.
- **Plain-language-first (`anvil/lib/snippets/plain_language.md`)**: every skeleton term must be intelligible to a domain-literate outsider unless defined inline; body expansion keeps ordinary-language explanations ahead of formal terms.
- **Label-once-then-ledger (#747)**: when ≥3 claims share a provenance status, state it once at body level and list individual claims in an `exhibits/` ledger table (`Status` column); do not repeat inline hedges at each point of use (avoids dim 9 redundancy).
- **Render & `.latest` non-blocking contracts (steps 9.5–9.6)**: `render_phase.py` exits 0 on all failure modes (missing pandoc/PDF engine, gate findings) and records `phases.render` + `render_gate` in `_progress.json`; `latest_phase.py` (`update_latest_symlinks`) preserves operator-pinned `.latest*` symlinks unless `--force` is passed.
