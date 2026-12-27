"""Per-thread collection tests for `anvil:project-book` (issue #596).

The "critic evidence is tied to the staged version" block (#1629) pins
the rule that a review / audit sibling describes exactly one version: only
the staged version's own siblings feed its state, quality warnings and next
command, and a sibling for any other version is carried separately,
labelled with the version it describes.

The "state follows the staged version's own critics" block (#1680) pins
how that state is derived: from the review and audit siblings, never from
a review phase in the version directory's ``_progress.json`` (no command
writes one there).
"""

from __future__ import annotations

import json
import os

import pytest

from _book_fixtures import make_thread
from _project_book_skill_lib import collect as CL


def test_empty_thread_no_dir(tmp_path):
    info = CL.collect_thread(tmp_path, "ghost", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_EMPTY
    assert info.resolved_dir is None
    assert info.needs_placeholder is True
    assert info.next_command.endswith("draft")
    assert any("EMPTY" in w for w in info.warnings)


def test_empty_thread_dir_without_versions(tmp_path):
    make_thread(tmp_path, "appendix", version=None)
    info = CL.collect_thread(tmp_path, "appendix", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_EMPTY
    assert info.needs_placeholder is True


def test_walk_to_highest_version(tmp_path):
    make_thread(tmp_path, "a", version=1, chapter=True)
    make_thread(tmp_path, "a", version=3, chapter=True)
    make_thread(tmp_path, "a", version=2, chapter=True)
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.resolved_name == "a.3"
    assert info.needs_placeholder is False


def test_pinned_symlink_wins_over_highest(tmp_path):
    make_thread(tmp_path, "a", version=1, chapter=True)
    make_thread(tmp_path, "a", version=2, chapter=True)
    # Pin .latest at v1 even though v2 exists.
    link = tmp_path / "a" / "a.latest"
    os.symlink("a.1", link)
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.resolved_dir.name == "a.1"


def test_state_from_progress_phases(tmp_path):
    """No critic has read this version: its own `draft` phase decides."""
    make_thread(tmp_path, "a", version=1, chapter=True, phases=["draft"])
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_DRAFTED
    assert info.next_command.endswith("review")


def test_state_revised(tmp_path):
    """A revised version dir records `revise`, the phase the command writes."""
    make_thread(tmp_path, "a", version=1, chapter=True, phases=["revise"])
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_REVISED
    assert info.next_command.endswith("review")


def test_missing_chapter_file_needs_placeholder(tmp_path):
    make_thread(tmp_path, "a", version=1, chapter=False)
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.needs_placeholder is True
    assert any("no `chapter.tex`" in w for w in info.warnings)


def test_score_from_review_sibling(tmp_path):
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=41,
        rubric_total=44,
        advance_threshold=39,
    )
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.score == 41
    assert info.rubric_total == 44
    assert info.advance_threshold == 39


def test_below_threshold_warning(tmp_path):
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=30,
        advance_threshold=39,
    )
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert any("below the advance threshold" in w for w in info.warnings)


def test_staged_version_review_chosen(tmp_path):
    make_thread(
        tmp_path, "a", version=1, chapter=True, review_score=20, advance_threshold=39
    )
    # The staged (highest) version carries its own, better-scored review.
    make_thread(
        tmp_path, "a", version=2, chapter=True, review_score=42, advance_threshold=39
    )
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.score == 42
    # The staged version's review is the thread's latest: nothing to label.
    assert info.other_review is None
    assert not any("below the advance threshold" in w for w in info.warnings)


def test_clean_audit_promotes_state(tmp_path):
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["revise"],
        review_score=41,
        audit="clean",
    )
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_AUDITED
    assert info.audit_state == "clean"
    assert info.next_command is None
    assert info.warnings == []


def test_flagged_audit_does_not_promote(tmp_path):
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=41,
        audit="flagged",
    )
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.audit_state == "flagged"
    assert info.state == CL.STATE_READY
    assert info.next_command.endswith("audit")
    assert any(
        "`a`: the audit of `a.1` is flagged — the chapter is not AUDITED." in w
        for w in info.warnings
    )


# --- state follows the staged version's own critics (#1680) --------------
#
# A version directory's `_progress.json` records only what draft / revise
# write there; the review and audit phases live in the siblings' own
# progress files. So REVIEWED, READY and AUDITED are read off the siblings.


def test_advancing_review_without_audit_is_ready(tmp_path):
    """A reviewed chapter is past review: the next step is its audit."""
    make_thread(tmp_path, "a", review_score=41)
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_READY
    assert info.audit_state is None
    assert info.next_command.endswith("audit")
    assert info.warnings == []


def test_below_threshold_review_is_reviewed_and_sent_to_revise(tmp_path):
    make_thread(tmp_path, "a", review_score=30)
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_REVIEWED
    assert info.next_command.endswith("revise")


def test_below_threshold_review_with_clean_audit_stays_reviewed(tmp_path):
    """The issue's `below` chapter: a clean audit must not promote a 30/44 review."""
    make_thread(tmp_path, "a", review_score=30, audit="clean")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.audit_state == "clean"
    assert info.state == CL.STATE_REVIEWED
    assert info.next_command.endswith("revise")
    assert any("below the advance threshold" in w for w in info.warnings)


def test_flagged_review_with_clean_audit_stays_reviewed(tmp_path):
    """The issue's `flaggedreview` chapter: 42/44, one critical flag, clean audit."""
    make_thread(tmp_path, "a", review_score=42, review_critical=True, audit="clean")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.audit_state == "clean"
    assert info.state == CL.STATE_REVIEWED
    assert info.next_command.endswith("revise")
    assert any(
        "`a`: the review of `a.1` carries a critical flag" in w for w in info.warnings
    )
    assert not any("below the advance threshold" in w for w in info.warnings)


def test_dimension_marked_critical_blocks_advance(tmp_path):
    """A per-dimension `critical` forces BLOCK in `aggregate`, like a flag does."""
    thread = make_thread(tmp_path, "a", review_score=42, audit="clean")
    payload = thread / "a.1.review" / "_review.json"
    review = json.loads(payload.read_text())
    review["scores"][0]["critical"] = True
    payload.write_text(json.dumps(review), encoding="utf-8")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.state == CL.STATE_REVIEWED


def test_pending_dependency_flag_withholds_advance(tmp_path):
    """An unresolved marker withholds READY/AUDITED (the terminal-state gate, #842)."""
    thread = make_thread(tmp_path, "a", review_score=42, audit="clean")
    payload = thread / "a.1.review" / "_review.json"
    review = json.loads(payload.read_text())
    review["critical_flags"] = [
        {"type": "pending_dependency", "justification": "awaiting a measurement"}
    ]
    payload.write_text(json.dumps(review), encoding="utf-8")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.review_blocked is True
    assert info.state == CL.STATE_REVIEWED
    assert info.next_command.endswith("revise")


def test_review_without_stamped_threshold_does_not_advance(tmp_path):
    """A pre-v0.4.0 review carries no threshold to advance against."""
    make_thread(tmp_path, "a", review_score=42, advance_threshold=None, audit="clean")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.score == 42
    assert info.advance_threshold is None
    assert info.state == CL.STATE_REVIEWED


def test_unreadable_review_does_not_advance(tmp_path):
    thread = make_thread(tmp_path, "a")
    review = thread / "a.1.review"
    review.mkdir()
    (review / "_review.json").write_text("{not json", encoding="utf-8")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.score is None
    assert info.state == CL.STATE_REVIEWED
    assert info.next_command.endswith("revise")


def test_audit_alone_does_not_make_audited(tmp_path):
    """AUDITED needs an advancing review; an audited, unreviewed text is DRAFTED."""
    make_thread(tmp_path, "a", phases=["draft"], audit="clean")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.audit_state == "clean"
    assert info.state == CL.STATE_DRAFTED
    assert info.next_command.endswith("review")


def test_unreadable_audit_is_ready_and_warned(tmp_path):
    """An audit sibling that does not load shows an audit ran, not that it passed."""
    make_thread(tmp_path, "a", review_score=41)
    audit = tmp_path / "a" / "a.1.audit"
    audit.mkdir()
    (audit / "_review.json").write_text("{not json", encoding="utf-8")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.audit_state == "present"
    assert info.state == CL.STATE_READY
    assert info.next_command.endswith("audit")
    assert any(
        "`a`: the audit of `a.1` could not be read — the chapter is not AUDITED." in w
        for w in info.warnings
    )


def test_flagged_corpus_audit_withholds_audited(tmp_path, monkeypatch):
    """Memoir's corpus tier: a clean `.audit` is not enough."""
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    make_thread(tmp_path, "a", review_score=41, audit="clean", corpus_audit="flagged")
    info = CL.collect_thread(
        tmp_path, "a", chapter_filename="chapter.tex", artifact_type="memoir"
    )
    assert info.audit_state == "clean"
    assert info.corpus_audit_state == "flagged"
    assert info.state == CL.STATE_READY
    assert info.next_command == "/anvil:memoir-audit"
    assert any(
        "`a`: the corpus audit of `a.1` is flagged — the chapter is not AUDITED." in w
        for w in info.warnings
    )


def test_clean_corpus_audit_promotes(tmp_path):
    make_thread(tmp_path, "a", review_score=41, audit="clean", corpus_audit="clean")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.corpus_audit_state == "clean"
    assert info.state == CL.STATE_AUDITED
    assert info.next_command is None
    assert info.warnings == []


@pytest.mark.parametrize("previous", ["true", "false"])
@pytest.mark.parametrize(
    "headings",
    [
        ("## Current verdict", "## Previous audit"),
        ("## Current verdict", "Previous audit\n--------------"),
        ("Current verdict\n===============", "Previous audit\n=============="),
        ("## Current verdict", "Previous\naudit\n--------------"),
    ],
    ids=["atx", "setext-level-two", "setext-level-one", "wrapped-setext"],
)
def test_pending_audit_with_previous_verdict_keeps_chapter_drafted(
    tmp_path, previous, headings
):
    thread = make_thread(tmp_path, "a")
    audit = thread / "a.1.audit"
    audit.mkdir()
    (audit / "_meta.json").write_text('{"critic": "audit"}')
    (audit / "_summary.md").write_text("# Audit summary\n")
    (audit / "findings.md").write_text("# Findings\n")
    current_heading, previous_heading = headings
    (audit / "verdict.md").write_text(
        f"{current_heading}\n\nPending verification.\n\n"
        f"{previous_heading}\n\n**audit_clean: {previous}.**\n"
    )

    with pytest.warns(DeprecationWarning, match="legacy ip-uspto triple"):
        info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.audit_state == "present"
    assert info.state == CL.STATE_DRAFTED


# --- critic evidence is tied to the staged version (#1629) ---------------


def _revised_after_audit(tmp_path, slug="a"):
    """v1 reviewed 42/44 + clean audit, then a revised v2 no critic has read."""
    make_thread(
        tmp_path,
        slug,
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=42,
        audit="clean",
    )
    make_thread(tmp_path, slug, version=2, chapter=True, phases=["revise"])


def test_audit_of_superseded_version_does_not_promote(tmp_path):
    """The #1629 defect: v1's clean audit reported the revised v2 AUDITED."""
    _revised_after_audit(tmp_path)
    info = CL.collect_thread(
        tmp_path, "a", chapter_filename="chapter.tex", artifact_type="memoir"
    )
    assert info.resolved_name == "a.2"
    assert info.state == CL.STATE_REVISED
    # No critic read the staged text: its own evidence is empty.
    assert info.score is None
    assert info.rubric_total is None
    assert info.advance_threshold is None
    assert info.audit_state is None
    assert any("has not converged" in w for w in info.warnings)
    assert info.next_command is not None
    assert info.next_command.endswith("review")


def test_superseded_evidence_is_kept_labelled_with_its_version(tmp_path):
    _revised_after_audit(tmp_path)
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.other_review is not None
    assert info.other_review.version == "a.1"
    assert info.other_review.score == 42
    assert info.other_review.rubric_total == 44
    assert info.other_audit is not None
    assert info.other_audit.version == "a.1"
    assert info.other_audit.state == "clean"


def test_other_version_low_score_raises_no_threshold_warning(tmp_path):
    """A below-threshold score for other text is not a warning about this text."""
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=20,
        advance_threshold=39,
    )
    make_thread(tmp_path, "a", version=2, chapter=True, phases=["revise"])
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.score is None
    assert info.other_review.score == 20
    assert not any("below the advance threshold" in w for w in info.warnings)


def test_pinned_version_ignores_audit_of_newer_version(tmp_path):
    """Pin `.latest` at an unreviewed v1 while only v2 was audited: v1 is not AUDITED."""
    make_thread(tmp_path, "a", version=1, chapter=True, phases=["draft"])
    make_thread(
        tmp_path,
        "a",
        version=2,
        chapter=True,
        phases=["revise"],
        review_score=42,
        audit="clean",
    )
    os.symlink("a.1", tmp_path / "a" / "a.latest")
    info = CL.collect_thread(
        tmp_path, "a", chapter_filename="chapter.tex", artifact_type="memoir"
    )
    assert info.resolved_name == "a.1"
    # No critic has read v1: it is still a draft of its own.
    assert info.state == CL.STATE_DRAFTED
    assert info.score is None
    assert info.audit_state is None
    assert info.other_review.version == "a.2"
    assert info.other_audit.version == "a.2"
    assert info.other_audit.state == "clean"
    assert any("has not converged" in w for w in info.warnings)
    assert info.next_command.endswith("review")


def test_pinned_version_uses_its_own_evidence_over_newer(tmp_path):
    """A pinned v1 is judged on v1's review/audit; v2's stay labelled."""
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=30,
        advance_threshold=39,
        audit="clean",
    )
    make_thread(
        tmp_path,
        "a",
        version=2,
        chapter=True,
        phases=["revise"],
        review_score=42,
        advance_threshold=39,
        audit="flagged",
    )
    os.symlink("a.1", tmp_path / "a" / "a.latest")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.resolved_name == "a.1"
    # v1's own clean audit does not promote its below-threshold review;
    # v2's flag is not v1's.
    assert info.state == CL.STATE_REVIEWED
    assert info.audit_state == "clean"
    assert info.score == 30
    assert any("review score 30/44 is below" in w for w in info.warnings)
    assert info.next_command.endswith("revise")
    assert info.other_review.version == "a.2"
    assert info.other_review.score == 42
    assert info.other_audit.version == "a.2"
    assert info.other_audit.state == "flagged"


def test_audit_of_staged_version_promotes_despite_older_flag(tmp_path):
    """A flagged v1 audit does not hold back a cleanly audited v2."""
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=30,
        audit="flagged",
    )
    make_thread(
        tmp_path,
        "a",
        version=2,
        chapter=True,
        phases=["revise"],
        review_score=41,
        audit="clean",
    )
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.resolved_name == "a.2"
    assert info.state == CL.STATE_AUDITED
    assert info.audit_state == "clean"
    assert info.score == 41
    assert info.next_command is None
    assert info.other_review is None
    assert info.other_audit is None


def test_real_latest_dir_is_not_described_by_numbered_siblings(tmp_path):
    """A real (non-symlink) `.latest` dir has no number: `a.1.audit` is not its audit."""
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=42,
        audit="clean",
    )
    latest = tmp_path / "a" / "a.latest"
    latest.mkdir()
    (latest / "chapter.tex").write_text("\\chapter{a}\nLatest text.\n")
    # The framework-maintained convenience link aliases v1's review; it
    # still describes v1, not the real `.latest` dir.
    os.symlink("a.1.review", tmp_path / "a" / "a.latest.review")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.resolved_name == "a.latest"
    assert info.state == CL.STATE_DRAFTED
    assert info.score is None
    assert info.audit_state is None
    assert info.other_review.version == "a.1"
    assert info.other_audit.version == "a.1"


def test_real_latest_dir_uses_its_own_siblings(tmp_path):
    """`a.latest.review/` and `a.latest.audit/` (real dirs) are the `a.latest/` critics."""
    thread = make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=41,
        audit="clean",
    )
    latest = thread / "a.latest"
    latest.mkdir()
    (latest / "chapter.tex").write_text("\\chapter{a}\nLatest text.\n")
    # Re-home the fixture's critics as the unnumbered dir's own siblings.
    for tag in ("review", "audit"):
        (thread / f"a.1.{tag}").rename(thread / f"a.latest.{tag}")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.resolved_name == "a.latest"
    assert info.score == 41
    assert info.audit_state == "clean"
    assert info.state == CL.STATE_AUDITED
    assert info.other_review is None
    assert info.other_audit is None


def test_custom_chapter_filename(tmp_path):
    make_thread(tmp_path, "a", version=1, chapter=True, chapter_filename="ch.tex")
    info = CL.collect_thread(tmp_path, "a", chapter_filename="ch.tex")
    assert info.needs_placeholder is False
    assert info.chapter_source.name == "ch.tex"


# --- `{slug}` chapter-filename templating (#864) -------------------------


def test_resolve_chapter_filename_substitutes_slug():
    assert CL.resolve_chapter_filename("{slug}.tex", "00-introduction") == (
        "00-introduction.tex"
    )


def test_resolve_chapter_filename_is_noop_without_token():
    """A literal filename passes through unchanged — no `.format()` blowup."""
    assert CL.resolve_chapter_filename("chapter.tex", "a") == "chapter.tex"
    assert CL.resolve_chapter_filename("ch{1}.tex", "a") == "ch{1}.tex"


def test_slug_template_resolves_slug_echo_chapter(tmp_path):
    """A memoir-shaped `<slug>.tex` body resolves under `{slug}.tex` (#864)."""
    make_thread(
        tmp_path,
        "00-introduction",
        version=1,
        chapter=True,
        chapter_filename="00-introduction.tex",
    )
    info = CL.collect_thread(
        tmp_path,
        "00-introduction",
        chapter_filename="{slug}.tex",
        artifact_type="memoir",
    )
    assert info.needs_placeholder is False
    assert info.chapter_source.name == "00-introduction.tex"
    assert not any("placeholder chapter was staged" in w for w in info.warnings)


def test_slug_template_missing_chapter_warns_with_resolved_name(tmp_path):
    """The missing-chapter warning names the slug-resolved filename."""
    make_thread(tmp_path, "01-childhood", version=1, chapter=False)
    info = CL.collect_thread(
        tmp_path, "01-childhood", chapter_filename="{slug}.tex"
    )
    assert info.needs_placeholder is True
    assert any("`01-childhood.tex`" in w for w in info.warnings)
    assert not any("{slug}" in w for w in info.warnings)


def test_literal_default_still_matches_chapter_tex(tmp_path):
    """Regression: the pre-#864 literal default is unaffected."""
    make_thread(tmp_path, "a", version=1, chapter=True)
    info = CL.collect_thread(tmp_path, "a", chapter_filename="chapter.tex")
    assert info.needs_placeholder is False
    assert info.chapter_source.name == "chapter.tex"


def test_next_command_respects_antigravity_env(monkeypatch):
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    assert CL._next_command(CL.STATE_EMPTY, "memo") == "/anvil:memo-draft"
    assert CL._next_command(CL.STATE_REVIEWED, None) == "/anvil:<skill>-revise"

    monkeypatch.setenv("ANTIGRAVITY_AGENT", "1")
    assert CL._next_command(CL.STATE_EMPTY, "memo") == "/anvil-memo draft"
    assert CL._next_command(CL.STATE_REVIEWED, None) == "/anvil-<skill> revise"
