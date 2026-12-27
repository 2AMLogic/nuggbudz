"""End-to-end orchestration tests for `anvil:ip-search` (issue #957).

Covers the three terminal statuses (`ok` / `degraded` / `error`), the
no-overwrite rule that protects hand-annotated reference files, ranking
determinism, the corpus-selection ladder, and what the run report says a
USPTO search actually did (issue #1757) — all with an injected cassette
opener, never the live network.
"""

from __future__ import annotations

import urllib.error

import pytest
import yaml

from _ip_search_fixtures import (
    cassette_opener,
    failing_opener,
    fixed_clock,
    http_error,
    json_opener,
    make_thread,
    no_sleep,
    raising_opener,
    raw_opener,
    strict_uspto_opener,
    uspto_app,
    uspto_no_match,
    uspto_page,
    uspto_terms,
)
from _ip_search_skill_lib import orchestrate

PV_ENV = {"PATENTSVIEW_API_KEY": "test-key"}
ODP_ENV = {"USPTO_API_KEY": "odp-key"}


def _run(thread, opener=None, env=PV_ENV, **kw):
    return orchestrate.run(
        thread,
        env=env,
        opener=opener or cassette_opener("patentsview-thermal"),
        sleep=no_sleep,
        clock=fixed_clock,
        **kw,
    )


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


def test_writes_one_markdown_file_per_reference(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread)

    assert result.status == "ok"
    assert result.success
    out = thread / "prior-art"
    written = sorted(p.name for p in out.glob("*.md"))
    # The third cassette hit (a generic digital-calibration patent) shares
    # no inventive-feature vocabulary and is dropped by the default
    # ``min_score`` floor; see ``test_min_score_zero_keeps_every_hit``.
    assert written == ["jones-2018.md", "smith-2019.md"]
    assert len(result.written) == 2


def test_written_files_parse_as_the_critics_frontmatter_contract(tmp_path):
    thread = make_thread(tmp_path)
    _run(thread)

    text = (thread / "prior-art" / "smith-2019.md").read_text(encoding="utf-8")
    _, block, _rest = text.split("---\n", 2)
    data = yaml.safe_load(block)
    assert data["title"].startswith("Split-path excitation network")
    assert data["inventors"] == ["Marion Smith", "Kai Nakamura"]
    assert data["publication_date"] == "2019-04-16"
    assert data["kind"] == "patent"
    assert data["summary"]
    assert data["url"].startswith("https://patents.google.com/patent/")


def test_ranking_puts_the_closest_art_first(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, min_score=0)
    slugs = [r.slug for r in result.references]
    # The split-path excitation patent overlaps feature 3.1 heavily; the
    # generic digital-calibration patent overlaps nothing.
    assert slugs[0] == "smith-2019"
    assert slugs[-1] == "okafor-2012"


def test_zero_overlap_hits_are_dropped_by_default(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread)
    assert "okafor-2012" not in [r.slug for r in result.references]
    assert any("matched no inventive-feature" in w for w in result.warnings)


def test_min_score_zero_keeps_every_hit(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, min_score=0)
    assert len(result.written) == 3
    assert not any("matched no inventive-feature" in w for w in result.warnings)


def test_report_lists_queries_references_and_the_disclaimer(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread)
    assert "## Queries" in result.report
    assert "## References" in result.report
    assert "drafting aid" in result.report
    assert "3.1" in result.report


def test_max_references_caps_the_output(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, max_references=1)
    assert len(result.written) == 1
    assert result.references[0].slug == "smith-2019"


def test_explicit_query_bypasses_the_brief(tmp_path):
    thread = tmp_path / "no-brief"
    thread.mkdir()
    result = _run(thread, query="thermal compensation bridge")
    assert result.status == "ok"
    assert [f.ident for f in result.features] == ["q1"]
    assert result.written


def test_uspto_corpus_is_selectable(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(
        thread,
        env=ODP_ENV,
        opener=cassette_opener("uspto-odp-thermal"),
        corpus="uspto",
    )
    assert result.status == "ok"
    assert result.corpus == "uspto"
    assert {r.hit.source for r in result.references} == {"uspto"}


# ---------------------------------------------------------------------------
# What a run reports about its queries (issue #1757)
# ---------------------------------------------------------------------------


def test_report_gives_matched_returned_and_dropped_per_query(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread)
    [line] = [
        line
        for line in result.report.splitlines()
        if line.startswith("- `3.1`:")
    ]
    # PatentsView is asked for any term, so the line must not claim more.
    assert line == (
        "- `3.1`: any of 10 terms (title or abstract), newest first"
        " — matched 3, returned 3, dropped 0"
    )
    assert "terms required" not in result.report


def test_uspto_report_says_every_term_was_required(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(
        thread,
        env=ODP_ENV,
        opener=strict_uspto_opener([], usable_after=10),
        corpus="uspto",
    )
    assert "- `3.1`: all 10 terms required — matched " in result.report


def test_empty_search_warning_says_when_no_total_was_reported(tmp_path):
    thread = make_thread(tmp_path)
    no_count = json_opener(
        {"patentFileWrapperDataBag": [uspto_app() for _ in range(10)]}
    )
    result = _run(thread, env=ODP_ENV, opener=no_count, corpus="uspto")
    [warning] = [w for w in result.warnings if "no usable records" in w]
    assert "`3.1` matched not reported, returned " in warning
    assert "None" not in warning


def test_uspto_report_says_which_terms_a_relaxed_query_actually_used(tmp_path):
    thread = make_thread(tmp_path)
    seen = []
    result = _run(
        thread,
        env=ODP_ENV,
        opener=strict_uspto_opener(seen),
        corpus="uspto",
    )

    assert result.status == "ok"
    assert result.written
    requested = {q.ident: q.terms for q in result.queries}
    # Strict first, then the relaxed retry: ten terms become five, the
    # union's eight become four.
    assert [uspto_terms(r) for r in seen] == [10, 5, 10, 5, 8, 4]
    assert result.outcomes["3.1"].terms == requested["3.1"][:5]
    assert result.outcomes["3.1"].relaxations == 1
    [line] = [
        line
        for line in result.report.splitlines()
        if line.startswith("- `3.1`:")
    ]
    assert "relaxed 1× to 5 of 10 terms" in line
    assert "searched: " + ", ".join(requested["3.1"][:5]) in line
    assert "omitted: " + ", ".join(requested["3.1"][5:]) in line


def test_uspto_records_that_came_back_unusable_are_not_reported_as_no_results(
    tmp_path,
):
    thread = make_thread(tmp_path)
    newest_first = raw_opener(
        uspto_page([uspto_app() for _ in range(10)], 238442)
    )
    result = _run(thread, env=ODP_ENV, opener=newest_first, corpus="uspto")

    assert result.status == "ok"
    assert result.written == []
    assert "no results" not in result.report
    assert "no results" not in " ".join(result.warnings)
    [warning] = [w for w in result.warnings if "no usable records" in w]
    assert "`3.1` matched 238442, returned 30, dropped 30" in warning
    [line] = [
        line
        for line in result.report.splitlines()
        if line.startswith("- `3.1`:")
    ]
    assert line.endswith("matched 238442, returned 30, dropped 30 (3 pages)")


def test_uspto_404_no_match_is_a_clean_zero_not_a_degraded_run(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(
        thread,
        env=ODP_ENV,
        opener=failing_opener(uspto_no_match),
        corpus="uspto",
    )
    assert result.status == "ok"
    assert result.written == []
    assert any("no results" in w for w in result.warnings)


@pytest.mark.parametrize(
    "error",
    [
        http_error(401),
        http_error(403),
        http_error(404, body=b"<html>404 Not Found</html>"),
        urllib.error.URLError("down"),
    ],
)
def test_uspto_auth_and_unrecognized_failures_still_degrade(tmp_path, error):
    thread = make_thread(tmp_path)
    result = _run(
        thread, env=ODP_ENV, opener=raising_opener(error), corpus="uspto"
    )
    assert result.status == "degraded"
    assert result.written == []
    assert result.manual_urls


def test_relaxation_notes_are_separate_from_the_run_report(tmp_path):
    """The step's report carries them; the run report has its own section."""

    thread = make_thread(tmp_path)
    result = _run(
        thread, env=ODP_ENV, opener=strict_uspto_opener(), corpus="uspto"
    )
    assert not any("relaxed" in w for w in result.warnings)
    notes = orchestrate.relaxation_warnings(result)
    assert [note.split(" was relaxed")[0] for note in notes] == [
        "uspto query 3.1",
        "uspto query 3.2",
        "uspto query union",
    ]
    assert "searched: split-path, excitation, network, leg, ratio" in notes[0]
    assert orchestrate.relaxation_warnings(_run(thread)) == []


def test_auto_prefers_patentsview_when_both_keys_are_set(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(
        thread, env={"PATENTSVIEW_API_KEY": "p", "USPTO_API_KEY": "u"}
    )
    assert result.corpus == "patentsview"


# ---------------------------------------------------------------------------
# No-overwrite discipline
# ---------------------------------------------------------------------------


def test_an_already_collected_patent_is_skipped_not_clobbered(tmp_path):
    thread = make_thread(tmp_path)
    out = thread / "prior-art"
    out.mkdir()
    hand_written = out / "smith-2019.md"
    hand_written.write_text(
        "---\ntitle: hand-annotated\npatent_number: \"US10261234\"\n---\n"
        "Operator's own positioning note.\n",
        encoding="utf-8",
    )

    result = _run(thread)

    assert hand_written.read_text(encoding="utf-8").startswith(
        "---\ntitle: hand-annotated"
    )
    assert hand_written in result.skipped
    assert hand_written not in result.written


def test_a_hand_written_file_stating_the_number_in_prose_also_counts(tmp_path):
    """The already-collected scan reads the whole file, not just frontmatter."""

    thread = make_thread(tmp_path)
    out = thread / "prior-art"
    out.mkdir()
    note = out / "the-close-one.md"
    note.write_text(
        "# Close art\n\nSee US10261234 — split-path excitation.\n",
        encoding="utf-8",
    )

    result = _run(thread)

    assert note in result.skipped
    assert "US10261234" not in "".join(
        p.read_text(encoding="utf-8") for p in result.written
    )


def test_force_rewrites_an_already_collected_reference_in_place(tmp_path):
    thread = make_thread(tmp_path)
    out = thread / "prior-art"
    out.mkdir()
    stale = out / "smith-2019.md"
    stale.write_text(
        "---\npatent_number: \"US10261234\"\n---\nstale\n", encoding="utf-8"
    )

    result = _run(thread, force=True)

    rewritten = stale.read_text(encoding="utf-8")
    assert "stale" not in rewritten
    assert "Split-path excitation network" in rewritten
    assert result.skipped == []
    # Rewritten in place — no duplicate ``smith-2019-2.md`` was minted.
    assert not (out / "smith-2019-2.md").exists()


def test_rerun_is_idempotent_and_writes_nothing_new(tmp_path):
    thread = make_thread(tmp_path)
    first = _run(thread)
    snapshot = {
        p.name: p.read_text(encoding="utf-8")
        for p in (thread / "prior-art").glob("*.md")
    }

    second = _run(thread)

    assert second.written == []
    assert len(second.skipped) == len(first.written)
    assert {
        p.name: p.read_text(encoding="utf-8")
        for p in (thread / "prior-art").glob("*.md")
    } == snapshot


def test_an_unrelated_file_with_the_same_natural_slug_is_never_clobbered(tmp_path):
    """A different document that happens to own ``smith-2019.md``."""

    thread = make_thread(tmp_path)
    out = thread / "prior-art"
    out.mkdir()
    unrelated = out / "smith-2019.md"
    unrelated.write_text("operator's own note about something else\n", encoding="utf-8")

    # ``force`` proves the collision-avoidance is in the slugger, not in
    # the skip-if-exists branch.
    result = _run(thread, force=True)
    slugs = [r.slug for r in result.references]
    assert "smith-2019-2" in slugs
    assert unrelated.read_text(encoding="utf-8") == (
        "operator's own note about something else\n"
    )


# ---------------------------------------------------------------------------
# Graceful degradation (the headline acceptance criterion)
# ---------------------------------------------------------------------------


def test_no_api_key_degrades_without_crashing_and_writes_nothing(tmp_path):
    thread = make_thread(tmp_path)
    result = orchestrate.run(thread, env={}, clock=fixed_clock)

    assert result.status == "degraded"
    assert result.success  # documented mode, exit 0
    assert result.written == []
    assert not (thread / "prior-art").exists()
    assert result.manual_urls
    assert all(
        u.startswith("https://patents.google.com/?q=") for u in result.manual_urls
    )


def test_no_key_report_names_the_env_vars_and_the_fallback(tmp_path):
    thread = make_thread(tmp_path)
    report = orchestrate.run(thread, env={}, clock=fixed_clock).report
    assert "PATENTSVIEW_API_KEY" in report
    assert "USPTO_API_KEY" in report
    assert "Google Patents" in report
    assert "wrote nothing" in report


def test_named_corpus_without_its_key_degrades_with_a_targeted_hint(tmp_path):
    thread = make_thread(tmp_path)
    result = orchestrate.run(
        thread, corpus="uspto", env={"PATENTSVIEW_API_KEY": "p"}, clock=fixed_clock
    )
    assert result.status == "degraded"
    assert any("USPTO_API_KEY" in w for w in result.warnings)


def test_rejected_key_degrades(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, opener=raising_opener(http_error(403)))
    assert result.status == "degraded"
    assert result.written == []
    assert any("403" in w for w in result.warnings)


def test_unreachable_endpoint_degrades(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, opener=raising_opener(urllib.error.URLError("down")))
    assert result.status == "degraded"
    assert result.manual_urls


def test_malformed_response_degrades(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, opener=raw_opener(b"<html/>"))
    assert result.status == "degraded"
    assert result.written == []


def test_zero_results_is_ok_with_a_warning_not_an_error(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, opener=cassette_opener("patentsview-empty"))
    assert result.status == "ok"
    assert result.written == []
    assert any("no results" in w for w in result.warnings)


def test_records_the_corpus_could_not_map_degrade_cleanly(tmp_path):
    thread = make_thread(tmp_path)
    result = _run(thread, opener=json_opener({"surprise": True}))
    assert result.status == "degraded"


# ---------------------------------------------------------------------------
# Input errors
# ---------------------------------------------------------------------------


def test_missing_brief_without_query_is_an_error_not_a_crash(tmp_path):
    thread = tmp_path / "bare-thread"
    thread.mkdir()
    result = _run(thread)
    assert result.status == "error"
    assert not result.success
    assert any("BRIEF.md" in w for w in result.warnings)
    assert not (thread / "prior-art").exists()
