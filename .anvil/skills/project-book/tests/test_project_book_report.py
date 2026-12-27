"""Build-report tests for `anvil:project-book` (issue #596)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from _book_fixtures import default_documents, make_thread, write_brief
from _project_book_skill_lib import collect as CL
from _project_book_skill_lib import config as C
from _project_book_skill_lib import orchestrate as O
from _project_book_skill_lib import report as R


def _collect(tmp_path, slug, **kw):
    return CL.collect_thread(tmp_path, slug, chapter_filename="chapter.tex", **kw)


def test_report_table_rows(tmp_path):
    make_thread(
        tmp_path,
        "00-intro",
        version=5,
        chapter=True,
        phases=["revise"],
        review_score=41,
        audit="clean",
    )
    make_thread(
        tmp_path,
        "01-mid",
        version=3,
        chapter=True,
        phases=["draft"],
        review_score=37,
        advance_threshold=39,
    )
    threads = [_collect(tmp_path, "00-intro"), _collect(tmp_path, "01-mid")]
    threads.append(_collect(tmp_path, "appendix"))  # EMPTY
    md = R.render_report(
        project_name="example-memoir",
        threads=threads,
        ordering_source=O.ORDERING_BUILD_ORDER,
    )
    assert "| `00-intro` | .5 | AUDITED | 41/44 | clean |" in md
    assert "| `01-mid` | .3 | REVIEWED | 37/44 | — |" in md
    assert "| `appendix` | (none) | EMPTY | — | — |" in md


def test_report_warnings_section_populated(tmp_path):
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=20,
        advance_threshold=39,
    )
    threads = [_collect(tmp_path, "a"), _collect(tmp_path, "empty")]
    md = R.render_report(
        project_name="p", threads=threads, ordering_source=O.ORDERING_DOCUMENTS
    )
    assert "## Build warnings" in md
    assert "below the advance threshold" in md
    assert "EMPTY" in md
    assert "Placeholder chapters were generated" in md


def test_report_no_warnings_when_clean(tmp_path):
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["revise"],
        review_score=42,
        audit="clean",
    )
    threads = [_collect(tmp_path, "a")]
    md = R.render_report(
        project_name="p", threads=threads, ordering_source=O.ORDERING_DOCUMENTS
    )
    assert "None — every chapter resolved and converged." in md


# --- critic evidence is tied to the staged version (#1629) ---------------


def _chapter_row(md, slug):
    rows = [ln for ln in md.splitlines() if ln.startswith(f"| `{slug}` |")]
    assert len(rows) == 1, md
    return rows[0]


def test_report_labels_evidence_from_a_superseded_version(tmp_path, monkeypatch):
    """v1 reviewed + audited, v2 revised and unread: v2 is not shown as cleared."""
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=42,
        audit="clean",
    )
    make_thread(tmp_path, "a", version=2, chapter=True, phases=["revise"])
    threads = [_collect(tmp_path, "a", artifact_type="memoir")]
    md = R.render_report(
        project_name="p", threads=threads, ordering_source=O.ORDERING_DOCUMENTS
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .2 | REVISED | — (.1: 42/44) | — (.1: clean) | /anvil:memoir-review |"
    )
    assert "AUDITED" not in _chapter_row(md, "a")
    assert "`a`: state is REVISED (not READY/AUDITED)" in md
    assert "None — every chapter resolved and converged." not in md
    # The parenthesised cells are explained where the operator reads them.
    assert "describe a different version than the one staged" in md


def test_report_pinned_version_does_not_borrow_newer_audit(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=30,
        advance_threshold=39,
    )
    make_thread(
        tmp_path,
        "a",
        version=2,
        chapter=True,
        phases=["revise"],
        review_score=42,
        advance_threshold=39,
        audit="clean",
    )
    os.symlink("a.1", tmp_path / "a" / "a.latest")
    threads = [_collect(tmp_path, "a", artifact_type="memoir")]
    md = R.render_report(
        project_name="p", threads=threads, ordering_source=O.ORDERING_DOCUMENTS
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .1 | REVIEWED | 30/44 (.2: 42/44) | — (.2: clean) | "
        "/anvil:memoir-revise |"
    )
    assert "`a`: review score 30/44 is below the advance threshold 39." in md
    assert "describe a different version than the one staged" in md


def test_report_ignores_same_named_critic_links_from_another_book(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    old_thread = make_thread(tmp_path / "old-book", "a", review_score=42, audit="clean")
    current_book = tmp_path / "current-book"
    current_thread = make_thread(current_book, "a", phases=["revise"])
    for name in ("a.1.review", "a.1.audit"):
        (current_thread / name).symlink_to(old_thread / name, target_is_directory=True)

    md = R.render_report(
        project_name="p",
        threads=[_collect(current_book, "a", artifact_type="memoir")],
        ordering_source=O.ORDERING_DOCUMENTS,
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .1 | REVISED | — | — | /anvil:memoir-review |"
    )
    assert "chapter included but has not converged" in md


def test_report_skips_critic_links_when_looking_up_history(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    thread = make_thread(tmp_path, "a", version=1, review_score=42, audit="clean")
    make_thread(tmp_path, "a", version=2, phases=["revise"])
    make_thread(tmp_path, "a", version=3)
    (thread / "a.latest").symlink_to("a.2", target_is_directory=True)
    for tag in ("review", "audit"):
        (thread / f"a.2.{tag}").symlink_to(f"a.1.{tag}", target_is_directory=True)

    md = R.render_report(
        project_name="p",
        threads=[_collect(tmp_path, "a", artifact_type="memoir")],
        ordering_source=O.ORDERING_DOCUMENTS,
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .2 | REVISED | — (.1: 42/44) | — (.1: clean) | /anvil:memoir-review |"
    )


def test_report_accepts_original_thread_info_positional_signature(tmp_path):
    thread_dir = tmp_path / "a"
    version_dir = thread_dir / "a.1"
    thread = CL.ThreadInfo(
        "a",
        thread_dir,
        version_dir,
        "a.1",
        version_dir / "chapter.tex",
        CL.STATE_REVIEWED,
        38,
        44,
        39,
        None,
        "/anvil:memoir-revise",
        False,
        ["Review score is below the advance threshold."],
    )
    md = R.render_report(
        project_name="p", threads=[thread], ordering_source=O.ORDERING_DOCUMENTS
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .1 | REVIEWED | 38/44 | — | /anvil:memoir-revise |"
    )
    assert "- Review score is below the advance threshold." in md
    assert "Placeholder chapters were generated" not in md


def test_report_audit_of_staged_version_is_unlabelled(tmp_path):
    """Current evidence renders exactly as before — no parenthetical, no legend."""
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
    threads = [_collect(tmp_path, "a")]
    md = R.render_report(
        project_name="p", threads=threads, ordering_source=O.ORDERING_DOCUMENTS
    )
    assert _chapter_row(md, "a") == "| `a` | .2 | AUDITED | 41/44 | clean | — |"
    assert "describe a different version than the one staged" not in md
    assert "None — every chapter resolved and converged." in md


# --- the report row follows the critic-derived state (#1680) --------------


def test_report_row_below_threshold_review_with_clean_audit(tmp_path, monkeypatch):
    """The issue's `below` chapter: REVIEWED with a revise command, not AUDITED."""
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    make_thread(tmp_path, "a", review_score=30, audit="clean")
    md = R.render_report(
        project_name="p",
        threads=[_collect(tmp_path, "a", artifact_type="memoir")],
        ordering_source=O.ORDERING_DOCUMENTS,
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .1 | REVIEWED | 30/44 | clean | /anvil:memoir-revise |"
    )
    assert "`a`: review score 30/44 is below the advance threshold 39." in md
    assert "`a`: state is REVIEWED (not READY/AUDITED)" in md


def test_report_row_flagged_review_with_clean_audit(tmp_path, monkeypatch):
    """The issue's `flaggedreview` chapter: not AUDITED with no next command."""
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    make_thread(tmp_path, "a", review_score=42, review_critical=True, audit="clean")
    md = R.render_report(
        project_name="p",
        threads=[_collect(tmp_path, "a", artifact_type="memoir")],
        ordering_source=O.ORDERING_DOCUMENTS,
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .1 | REVIEWED | 42/44 | clean | /anvil:memoir-revise |"
    )
    assert (
        "`a`: the review of `a.1` carries a critical flag — the chapter does "
        "not advance." in md
    )


def test_report_row_flagged_corpus_audit_with_clean_audit(tmp_path, monkeypatch):
    """A clean `.audit` cell with a READY row is explained by the warnings."""
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    make_thread(tmp_path, "a", review_score=41, audit="clean", corpus_audit="flagged")
    md = R.render_report(
        project_name="p",
        threads=[_collect(tmp_path, "a", artifact_type="memoir")],
        ordering_source=O.ORDERING_DOCUMENTS,
    )
    assert _chapter_row(md, "a") == (
        "| `a` | .1 | READY | 41/44 | clean | /anvil:memoir-audit |"
    )
    assert (
        "`a`: the corpus audit of `a.1` is flagged — the chapter is not AUDITED." in md
    )


# --- the shipped reviewed examples (#1680) ---------------------------------
#
# The issue was found on these two threads, and both came out DRAFTED /
# REVISED with a recommendation to review again. Their reviews are legacy
# prose triples, a shape the fixtures' canonical `_review.json` does not
# exercise. With the audit siblings taken away, what remains is a chapter
# whose review advances and whose audit has not run: READY, next audit.

_SKILLS_DIR = Path(__file__).resolve().parents[2]

# The shipped reviews are legacy prose triples; `load_review` warns on
# those, and the adapter is not what these tests are about.
_LEGACY_TRIPLE_QUIET = pytest.mark.filterwarnings("ignore::DeprecationWarning")


@_LEGACY_TRIPLE_QUIET
@pytest.mark.parametrize(
    "project, slug, artifact_type, version, score, audit_command",
    [
        (
            "memoir/examples/grani-memoir-mini",
            "00-introduction",
            "memoir",
            ".1",
            41,
            "/anvil:memoir-audit",
        ),
        (
            "spec/examples/botho-bridge-spec",
            "botho-bridge-spec",
            "spec",
            ".2",
            44,
            "/anvil:spec-audit",
        ),
    ],
)
def test_reviewed_example_without_audit_siblings_is_ready(
    tmp_path,
    monkeypatch,
    project,
    slug,
    artifact_type,
    version,
    score,
    audit_command,
):
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    book = tmp_path / "book"
    shutil.copytree(_SKILLS_DIR / project, book)
    for pattern in (f"{slug}.*.audit", f"{slug}.*.corpus-audit"):
        for sibling in (book / slug).glob(pattern):
            shutil.rmtree(sibling)
    threads = [
        CL.collect_thread(
            book,
            slug,
            chapter_filename="{slug}.tex",
            artifact_type=artifact_type,
        )
    ]
    info = threads[0]
    assert (info.resolved_name, info.score, info.advance_threshold) == (
        slug + version,
        score,
        39,
    )
    assert info.state == CL.STATE_READY
    assert info.next_command == audit_command
    assert info.warnings == []
    md = R.render_report(
        project_name="p", threads=threads, ordering_source=O.ORDERING_DOCUMENTS
    )
    assert _chapter_row(md, slug) == (
        f"| `{slug}` | {version} | READY | {score}/44 | — | {audit_command} |"
    )


def test_run_report_does_not_clear_a_revised_chapter(tmp_path, monkeypatch):
    """End to end through `run()`: the written report and the preview both hold."""
    monkeypatch.delenv("ANTIGRAVITY_AGENT", raising=False)
    write_brief(
        tmp_path,
        project="p",
        documents=default_documents(["a"], artifact_type="memoir"),
        build={"order": ["a"], "chapter_filename": "chapter.tex"},
    )
    make_thread(
        tmp_path,
        "a",
        version=1,
        chapter=True,
        phases=["draft"],
        review_score=42,
        audit="clean",
    )
    make_thread(
        tmp_path,
        "a",
        version=2,
        chapter=True,
        chapter_body="\\chapter{a}\nRevised text no critic has read.\n",
        phases=["revise"],
    )
    result = O.run(tmp_path, dry_run=False)
    # Preview assembly is preserved: missing current evidence never blocks.
    assert result.success is True
    staged = tmp_path / "book" / "chapters" / "a.tex"
    assert "Revised text no critic has read." in staged.read_text()
    md = (tmp_path / C.REPORT_FILENAME).read_text()
    assert _chapter_row(md, "a") == (
        "| `a` | .2 | REVISED | — (.1: 42/44) | — (.1: clean) | /anvil:memoir-review |"
    )
    assert "chapter included but has not converged" in md


def test_report_written_at_project_root_on_apply(tmp_path):
    slugs = ["a", "b"]
    write_brief(
        tmp_path,
        project="p",
        documents=default_documents(slugs),
        build={"order": slugs, "chapters_dir": "book/chapters"},
    )
    make_thread(tmp_path, "a", version=1, chapter=True, review_score=40)
    make_thread(tmp_path, "b", version=None)
    result = O.run(tmp_path, dry_run=False)
    report_path = tmp_path / C.REPORT_FILENAME
    assert report_path.is_file()
    assert result.report_path == report_path
    assert "# Book build report: p" in report_path.read_text()


def test_report_lists_excluded_slugs(tmp_path):
    make_thread(tmp_path, "a", version=1, chapter=True)
    make_thread(tmp_path, "b", version=1, chapter=True)
    threads = [_collect(tmp_path, "a")]
    md = R.render_report(
        project_name="p",
        threads=threads,
        ordering_source=O.ORDERING_BUILD_ORDER,
        excluded_slugs=["b"],
    )
    assert "## Excluded" in md
    assert "`b`" in md
