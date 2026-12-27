"""Doc-discipline + adapter tests for the memo advance-threshold rule (issue #1752).

``memo-review`` step 7 computes ``advance = (total >= 35) AND (no critical
flags) AND (lint.errors == 0)``, and its step 7b ``advance_inconsistent``
check rejects a scorecard whose ``advance: true`` sits below the stamped
threshold. A reviewer that contradicts both and writes ``Total: 30 / 44``
together with ``Decision: advance: true`` produces a verdict that every
reader of a memo review must treat the same way. Before #1752 they did not:

- ``anvil/lib/critics.py::_adapt_memo_legacy`` compares the total to the
  threshold before it reads the ``Decision:`` hint, so it returns ``REVISE``;
- ``memo-revise`` step 4 read only ``advance`` and the critical flags, so it
  exited ``READY, no revision needed``;
- the ``commands/memo.md`` state table and the ``SKILL.md`` ``READY`` row
  were keyed on ``advance`` alone.

This file asserts that the three documents carry the threshold condition and
that the adapter they now follow decides the case as ``REVISE``. The command
docs drive an LLM-driven reviser, so the document assertions match text in
the markdown; the adapter assertions run the real function. #1752 leaves the
adapter untouched, so one deliberate difference stays: a legacy review that
states no cutoff and stamps none is held to its point pool (44) by the
adapter, while the docs fall back to 35. ``Total: 30 / 44`` is below both.

Per the per-skill test filename convention (#58), this file is named
``test_memo_verdict_threshold_docs.py``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from anvil.lib.critics import _adapt_memo_legacy
from anvil.lib.review_schema import Verdict

_HERE = Path(__file__).resolve().parent
_SKILL_ROOT = _HERE.parent
_REVISE_MD = _SKILL_ROOT / "commands" / "memo-revise.md"
_MEMO_MD = _SKILL_ROOT / "commands" / "memo.md"
_SKILL_MD = _SKILL_ROOT / "SKILL.md"

_STEP_4_LABEL = "4. **Verdict pre-check**"
_STEP_5_LABEL = "5. **Initialize `_progress.json`**"
_READY_EXIT = "`READY`, no revision needed"
_THROUGH_THRESHOLD = "at or above the threshold"

_WEIGHTS = (5, 6, 6, 6, 4, 5, 4, 4, 4)


def _read(path: Path) -> str:
    assert path.exists(), f"expected to exist: {path}"
    return path.read_text(encoding="utf-8")


def _step_4(body: str) -> str:
    """The step 4 paragraph of ``memo-revise.md``, from its label to step 5's."""
    return body[body.index(_STEP_4_LABEL) : body.index(_STEP_5_LABEL)]


def _sentences(text: str) -> list[str]:
    """Split on a period followed by whitespace, so ``critics.py::x`` stays whole."""
    return re.split(r"(?<=\.)\s+", text)


def _row(text: str, state: str) -> str:
    """The cells of the state-table row whose first cell is the bare ```state```."""
    match = re.search(rf"^\s*\|\s*`{state}`\s*\|\s*([^|]+)\|", text, re.MULTILINE)
    assert match, f"no table row for state {state!r}"
    return match.group(1)


def _reviewed_rows(text: str) -> dict[str, str]:
    """Map each ``REVIEWED`` row's parenthesised condition to its recommendation."""
    rows: dict[str, str] = {}
    pattern = re.compile(r"^\s*\|\s*`REVIEWED`\s*\((?P<cond>[^)]*)\)\s*\|\s*(?P<next>[^|]+)\|", re.MULTILINE)
    for match in pattern.finditer(text):
        rows[match["cond"]] = match["next"]
    return rows


def _paragraph(text: str, opening: str) -> str:
    """The indented paragraph under step 4 of ``memo.md`` that opens with ``opening``."""
    assert opening in text, f"no paragraph opens with {opening!r}"
    lines: list[str] = []
    for line in text[text.index(opening) :].splitlines():
        if lines and not line.strip():
            break
        lines.append(line)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 1. memo-revise.md step 4
# ---------------------------------------------------------------------------


def test_revise_step4_ready_exit_needs_advance_flags_and_the_threshold():
    """Step 4 exits ``READY, no revision needed`` only when all three hold:
    ``advance == true``, 0 critical flags and a total at or above the
    threshold, on one line with the ``--polish`` / ``--reject`` proviso."""
    step4 = _step_4(_read(_REVISE_MD))
    exits = [s for s in _sentences(step4) if _READY_EXIT in s]
    assert len(exits) == 1, f"step 4 must state the READY exit once, found {len(exits)}"
    exit_sentence = exits[0]
    for condition in (
        "advance == true",
        "0 critical flags",
        "parse_memo_verdict_total",
        _THROUGH_THRESHOLD,
        "neither `--polish` nor `--reject` was passed",
    ):
        assert condition in exit_sentence, f"{condition!r} missing from the READY exit: {exit_sentence!r}"
    assert re.search(r"\bonly when\b", exit_sentence), (
        "the READY exit must be stated as the only case (\"only when\"), not as one option"
    )


def test_revise_step4_resolves_threshold_stated_then_stamped_then_default():
    """Step 4 names the threshold and its resolution order: the cutoff
    ``verdict.md`` states, else the review's ``_meta.json``
    ``advance_threshold``, else 35."""
    step4 = _step_4(_read(_REVISE_MD))
    assert "parse_memo_verdict_threshold" in step4, (
        "step 4 must read a stated cutoff through anvil/lib/critics.py::parse_memo_verdict_threshold"
    )
    stated = step4.index("parse_memo_verdict_threshold")
    stamped = re.search(r"`_meta\.json`\s*`advance_threshold`", step4)
    assert stamped, (
        "the fallback threshold must be the review's _meta.json advance_threshold"
    )
    stamped = stamped.start()
    default = re.search(r"else `?35`?", step4)
    assert default, "step 4 must name 35 as the threshold of last resort"
    assert stated < stamped < default.start(), (
        "step 4 must resolve the threshold in the adapter's order: stated cutoff, "
        "stamped advance_threshold, then 35"
    )


def test_revise_step4_revises_a_below_threshold_total_whatever_the_decision_says():
    """A total below the threshold is not ``READY``: step 4 sends it on to
    step 5 and names the adapter as the rule it follows."""
    step4 = _step_4(_read(_REVISE_MD))
    rule = [
        s
        for s in _sentences(step4)
        if "total below the threshold is not `READY`" in s
    ]
    assert rule, (
        "step 4 must state that a total below the threshold is not READY "
        "whatever the Decision line says (issue #1752)"
    )
    assert "whatever the `Decision:` line says" in rule[0], (
        "the rule must hold whatever the Decision line says"
    )
    assert re.search(r"proceeds? to step 5\b", step4), (
        "a below-threshold total must proceed to step 5 (revise), not exit"
    )
    assert "_adapt_memo_legacy" in step4, (
        "step 4 must name anvil/lib/critics.py::_adapt_memo_legacy as applying the same rule"
    )
    assert "`READY`, no revision needed" not in rule[0], (
        "the below-threshold sentence must not offer the READY exit"
    )


def test_revise_step4_defers_to_advance_only_when_no_total_is_stated():
    """With no ``Total`` to compare, step 4 decides on ``advance == true``
    and 0 critical flags, as the adapter does."""
    step4 = _step_4(_read(_REVISE_MD))
    assert re.search(r"states no `Total`[^.]*`advance == true`", step4), (
        "step 4 must say what decides when verdict.md states no Total"
    )


def test_revise_step4_keeps_no_go_and_operator_flag_bypasses():
    """The NO-GO refusal still comes first and the ``--polish`` /
    ``--reject`` bypass of step 4 is unchanged."""
    step4 = _step_4(_read(_REVISE_MD))
    assert step4.index("parse_memo_verdict_no_go") < step4.index(_READY_EXIT), (
        "the NO-GO check must still run before the READY exit"
    )
    assert re.search(
        r"when `--polish` or `--reject` IS passed[^.]*step 4 is skipped; proceed to step 5",
        step4,
    ), "the --polish / --reject bypass sentence must survive #1752 unchanged"


def test_revise_convergence_loop_stops_on_ready_not_on_advance_alone():
    """The convergence note loops until ``READY``, not until ``advance: true``."""
    body = _read(_REVISE_MD)
    loop = [s for s in _sentences(body) if s.startswith("Loop with `memo-review`")]
    assert loop, "memo-revise.md must keep its convergence loop note"
    assert "until `READY`" in loop[0], (
        "the loop must terminate on READY (step 4's three conditions), not on advance: true alone"
    )
    assert _THROUGH_THRESHOLD in loop[0], (
        "the loop note must say READY needs a total at or above the threshold"
    )


# ---------------------------------------------------------------------------
# 2. commands/memo.md — the portfolio orchestrator's state table
# ---------------------------------------------------------------------------


def test_orchestrator_sends_a_below_threshold_total_to_revise_or_blocked():
    """The ``memo-revise`` and ``BLOCKED`` rows cover a total below the
    threshold, at the same iteration-cap split as ``advance=false``."""
    rows = _reviewed_rows(_read(_MEMO_MD))
    under_cap = [cond for cond in rows if "under iteration cap" in cond]
    at_cap = [cond for cond in rows if "AT iteration cap" in cond]
    assert len(under_cap) == 1 and len(at_cap) == 1, (
        f"expected one under-cap and one at-cap REVIEWED row, got {sorted(rows)}"
    )
    for cond in (under_cap[0], at_cap[0]):
        assert "below threshold" in cond, f"{cond!r} must cover a total below the threshold"
        assert "`advance=false`" in cond, f"{cond!r} must still cover advance=false"
    assert "memo-revise <thread>" in rows[under_cap[0]], (
        "a below-threshold total under the cap must be recommended memo-revise"
    )
    assert "BLOCKED" in rows[at_cap[0]], (
        "a below-threshold total at the cap must be recommended BLOCKED"
    )


def test_orchestrator_advance_rows_require_the_threshold():
    """No ``advance=true`` row — held for a pending marker, or figures —
    admits a total below the threshold."""
    rows = _reviewed_rows(_read(_MEMO_MD))
    advance_rows = {cond: nxt for cond, nxt in rows.items() if "`advance=true`" in cond}
    assert len(advance_rows) == 2, (
        f"expected the pending-marker and figures rows keyed on advance=true, got {sorted(rows)}"
    )
    assert any("pending marker" in cond for cond in advance_rows), (
        "the unresolved-pending-marker row must still be keyed on advance=true"
    )
    assert any("figures" in cond for cond in advance_rows), (
        "the no-figures-yet row must still be keyed on advance=true"
    )
    for cond in advance_rows:
        assert _THROUGH_THRESHOLD in cond, (
            f"{cond!r} must require a total at or above the threshold (issue #1752)"
        )
    held = [nxt for cond, nxt in advance_rows.items() if "pending marker" in cond]
    assert held and "held" in held[0], "the pending-marker row must still hold the thread"


def test_orchestrator_states_the_threshold_rule_and_its_agreement_with_the_adapter():
    """The orchestrator names the threshold, its resolution order, and that
    a below-threshold total is treated like ``advance=false`` by the same
    rule the adapter applies."""
    para = _paragraph(_read(_MEMO_MD), "**Advance-threshold gate (issue #1752)**")
    for needle in (
        "`advance: true` alone does not make a thread ready",
        "`memo-revise` step 4",
        "`_meta.json`",
        "`advance_threshold`",
        "else 35",
        "whatever the `Decision:` line says",
        "exactly like `advance=false`",
        "_adapt_memo_legacy",
    ):
        assert needle in para, f"the advance-threshold gate paragraph must carry {needle!r}"
    assert para.index("`verdict.md` states") < para.index("`advance_threshold`") < para.index("else 35"), (
        "the gate must resolve the threshold in the adapter's order"
    )


def test_orchestrator_reads_the_stamped_threshold():
    """Step 2 reads the review's ``_meta.json`` ``advance_threshold``."""
    body = _read(_MEMO_MD)
    step2 = body[body.index("2. Group by slug.") : body.index("3. Compute the state-machine")]
    assert re.search(r"`_meta\.json`[^.\n]*`advance_threshold`|`advance_threshold`[^.\n]*`_meta\.json`", step2), (
        "the orchestrator's inputs must include the review's stamped advance_threshold"
    )


def test_orchestrator_pending_marker_paragraph_needs_the_threshold():
    """The #841 hold on ``READY`` applies to a thread that is otherwise
    ready — ``advance: true``, a total at or above the threshold, zero
    critical flags — so a below-threshold total is never merely held."""
    para = _paragraph(_read(_MEMO_MD), "**Pending-marker terminal gate (issue #841)**")
    assert re.search(
        r"thread with `advance: true`, a total at or above the threshold and zero critical flags "
        r"still reads as state `REVIEWED`, not `READY`",
        para,
    ), (
        "the pending-marker paragraph must require a total at or above the threshold "
        "before it holds a thread at REVIEWED (issue #1752)"
    )


# ---------------------------------------------------------------------------
# 3. SKILL.md — the READY row
# ---------------------------------------------------------------------------


def test_skill_ready_row_states_the_threshold_condition():
    """``READY`` needs ``advance: true``, a total at or above the advance
    threshold (with its resolution order) and zero unresolved critical flags."""
    row = _row(_read(_SKILL_MD), "READY")
    assert "`advance: true`" in row
    assert "total at or above the advance threshold" in row, (
        "the SKILL.md READY row must state the threshold condition (issue #1752)"
    )
    assert "zero unresolved critical flags" in row, (
        "the SKILL.md READY row must keep its critical-flag condition"
    )
    for needle in ("`verdict.md` states", "`advance_threshold`", "else 35"):
        assert needle in row, f"the READY row must name the threshold source {needle!r}"
    assert row.index("`verdict.md` states") < row.index("`advance_threshold`") < row.index("else 35"), (
        "the READY row must resolve the threshold in the adapter's order"
    )


def test_skill_thresholds_line_still_requires_revision_below_35():
    """The thresholds line beside the state table is the rule the row cites."""
    body = _read(_SKILL_MD)
    assert "**<35/44** requires revision" in body


# ---------------------------------------------------------------------------
# 4. The adapter decides the case the docs now describe
# ---------------------------------------------------------------------------

_SCORING_DIMENSIONS = (
    "Recommendation clarity",
    "Thesis coherence",
    "Evidence quality",
    "Risk honesty",
    "Market & competitive framing",
    "Financial reasoning",
    "Scope discipline",
    "Prose & structure",
    "Rhetorical economy",
)

_COMMENTS_MD = """\
### §2 — scope: expand, major

- **major**: the TAM figure has no source.
"""

_META = {
    "scorecard_kind": "human-verdict",
    "rubric_id": "anvil-memo-v2",
    "rubric_total": 44,
    "advance_threshold": 35,
}


def _scoring_md(scores: tuple[int, ...]) -> str:
    lines = [
        "| # | Dimension | Weight | Score | Justification |",
        "|---|-----------|--------|-------|---------------|",
    ]
    for num, (dimension, weight, score) in enumerate(
        zip(_SCORING_DIMENSIONS, _WEIGHTS, scores), start=1
    ):
        lines.append(f"| {num} | {dimension} | {weight} | {score} | justified |")
    return "\n".join(lines) + "\n"


def _verdict_md(total: int, advance: bool, decision_note: str = "") -> str:
    return (
        "# Review verdict\n\n"
        f"**Total**: {total} / 44\n"
        f"**Decision**: advance: {str(advance).lower()}{decision_note}\n\n"
        "## Critical flags\n\n"
        "- Lint: not raised\n"
        "- Summary-detail consistency: not raised\n"
    )


def _adapt(tmp_path: Path, total: int, scores: tuple[int, ...], *, meta: dict | None = _META, decision_note: str = ""):
    critic_dir = tmp_path / "acme-seed.2.review"
    critic_dir.mkdir()
    (critic_dir / "verdict.md").write_text(_verdict_md(total, True, decision_note))
    (critic_dir / "scoring.md").write_text(_scoring_md(scores))
    (critic_dir / "comments.md").write_text(_COMMENTS_MD)
    if meta is not None:
        (critic_dir / "_meta.json").write_text(json.dumps(meta))
    return _adapt_memo_legacy(critic_dir)


def test_adapter_revises_when_advance_is_true_but_the_total_is_below_the_threshold(tmp_path):
    """``Total: 30 / 44`` + ``advance: true``, no flags, stamped threshold
    35: the adapter returns ``REVISE``, the outcome step 4 now gives."""
    review = _adapt(tmp_path, total=30, scores=(4, 4, 4, 3, 3, 3, 3, 3, 3))
    assert review.total == 30
    assert review.critical_flags == []
    assert review.threshold == 35
    assert review.verdict == Verdict.REVISE


def test_adapter_holds_a_legacy_unstamped_review_to_its_point_pool(tmp_path):
    """With no stated cutoff and no stamp the adapter compares the total to
    the point pool, 44; ``30 / 44`` is below it all the same."""
    review = _adapt(tmp_path, total=30, scores=(4, 4, 4, 3, 3, 3, 3, 3, 3), meta=None)
    assert review.threshold == 44
    assert review.verdict == Verdict.REVISE


def test_adapter_advances_when_advance_is_true_and_the_total_meets_the_threshold(tmp_path):
    """``Total: 36 / 44`` + ``advance: true``, no flags: ``ADVANCE``, so a
    verdict the two readers agree on keeps its ``READY`` exit."""
    review = _adapt(tmp_path, total=36, scores=(5, 5, 5, 4, 4, 4, 3, 3, 3))
    assert review.verdict == Verdict.ADVANCE


def test_adapter_prefers_the_cutoff_the_verdict_states(tmp_path):
    """A cutoff ``verdict.md`` states outranks the stamp: ``36 / 44`` under a
    stated customer-facing threshold of 39 is ``REVISE``."""
    review = _adapt(
        tmp_path,
        total=36,
        scores=(5, 5, 5, 4, 4, 4, 3, 3, 3),
        decision_note=" (advance threshold ≥39, customer-facing tier)",
    )
    assert review.threshold == 39
    assert review.verdict == Verdict.REVISE
