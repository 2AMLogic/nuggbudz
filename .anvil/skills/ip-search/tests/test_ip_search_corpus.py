"""Corpus-client tests for `anvil:ip-search` (issue #957).

**No live network.** Every test injects a fake ``opener`` returning bytes
from a cassette under ``tests/cassettes/`` (the ``anvil/lib/cite.py``
precedent). The one opt-in live smoke test at the bottom is gated on an
explicit environment variable AND a real API key, so a default ``pytest``
run — from the repo root or from this directory standalone — never reaches
the network.

The behaviours under test are the ones the issue's acceptance criteria turn
on: a real query is built against a live corpus, and every failure mode
(no key, rejected key, unreachable endpoint, malformed body, zero hits)
degrades instead of crashing.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

from _ip_search_fixtures import (
    cassette_opener,
    failing_opener,
    http_error,
    json_opener,
    load_cassette,
    no_sleep,
    raising_opener,
    raw_opener,
    sequence_opener,
    uspto_app,
    uspto_no_match,
    uspto_page,
)
from _ip_search_skill_lib import brief_features, corpus, query

QUERY = query.build_queries(
    brief_features.features_from_query("thermal compensation bridge")
)[0]


# ---------------------------------------------------------------------------
# API-key resolution / graceful no-key degradation
# ---------------------------------------------------------------------------


def test_resolve_api_key_reads_the_documented_env_vars():
    assert (
        corpus.resolve_api_key("patentsview", {"PATENTSVIEW_API_KEY": "abc"})
        == "abc"
    )
    assert corpus.resolve_api_key("uspto", {"USPTO_API_KEY": "xyz"}) == "xyz"


def test_resolve_api_key_accepts_the_anvil_prefixed_alias():
    assert (
        corpus.resolve_api_key(
            "patentsview", {"ANVIL_PATENTSVIEW_API_KEY": "abc"}
        )
        == "abc"
    )


def test_resolve_api_key_returns_none_with_no_key_and_does_not_raise():
    assert corpus.resolve_api_key("patentsview", {}) is None
    assert corpus.resolve_api_key("uspto", {}) is None


def test_blank_key_is_treated_as_absent():
    assert corpus.resolve_api_key("patentsview", {"PATENTSVIEW_API_KEY": "  "}) is None


def test_available_corpora_respects_preference_order():
    env = {"USPTO_API_KEY": "u", "PATENTSVIEW_API_KEY": "p"}
    assert corpus.available_corpora(env) == ["patentsview", "uspto"]
    assert corpus.available_corpora({}) == []


def test_key_env_hint_names_the_variables():
    hint = corpus.key_env_hint("patentsview")
    assert "PATENTSVIEW_API_KEY" in hint


# ---------------------------------------------------------------------------
# PatentsView
# ---------------------------------------------------------------------------


def test_patentsview_request_carries_key_header_and_query():
    seen = []
    corpus.search_patentsview(
        QUERY, "secret-key", limit=5, opener=cassette_opener(
            "patentsview-thermal", record=seen
        )
    )
    assert len(seen) == 1
    req = seen[0]
    assert req.full_url.startswith(corpus.PATENTSVIEW_ENDPOINT)
    assert req.get_header("X-api-key") == "secret-key"
    params = urllib.parse.parse_qs(urllib.parse.urlparse(req.full_url).query)
    q = json.loads(params["q"][0])
    assert "thermal compensation bridge" in json.dumps(q)
    assert json.loads(params["o"][0]) == {"size": 5}


def test_patentsview_maps_a_hit_to_the_critic_field_vocabulary():
    hits = corpus.search_patentsview(
        QUERY, "k", opener=cassette_opener("patentsview-thermal")
    ).hits
    assert len(hits) == 3
    first = hits[0]
    assert first.patent_number == "US10261234"
    assert first.title.startswith("Split-path excitation network")
    assert first.publication_date == "2019-04-16"
    assert first.inventors == ["Marion Smith", "Kai Nakamura"]
    assert first.assignee == "Northline Sensors Inc"
    assert first.kind == "patent"
    assert first.source == "patentsview"
    assert first.url == "https://patents.google.com/patent/US10261234"


def test_patentsview_tolerates_a_hit_with_no_assignee():
    hits = corpus.search_patentsview(
        QUERY, "k", opener=cassette_opener("patentsview-thermal")
    ).hits
    assert hits[2].assignee is None
    assert hits[2].inventors == ["Ada Okafor"]


def test_patentsview_zero_results_is_not_an_error():
    hits = corpus.search_patentsview(
        QUERY, "k", opener=cassette_opener("patentsview-empty")
    ).hits
    assert hits == []


def test_patentsview_rejected_key_degrades():
    with pytest.raises(corpus.CorpusUnavailable) as exc:
        corpus.search_patentsview(
            QUERY, "bad", opener=raising_opener(http_error(403)), sleep=no_sleep
        )
    assert "403" in str(exc.value)


def test_patentsview_network_failure_degrades_after_retries():
    import urllib.error

    with pytest.raises(corpus.CorpusUnavailable) as exc:
        corpus.search_patentsview(
            QUERY,
            "k",
            opener=raising_opener(urllib.error.URLError("down")),
            sleep=no_sleep,
        )
    assert "network failure" in str(exc.value)


def test_patentsview_non_json_body_degrades():
    with pytest.raises(corpus.CorpusUnavailable):
        corpus.search_patentsview(
            QUERY, "k", opener=raw_opener(b"<html>nope</html>"), sleep=no_sleep
        )


def test_patentsview_error_flag_degrades():
    with pytest.raises(corpus.CorpusUnavailable):
        corpus.search_patentsview(
            QUERY,
            "k",
            opener=json_opener({"error": True, "message": "bad query"}),
            sleep=no_sleep,
        )


def test_patentsview_unknown_shape_degrades_rather_than_keyerrors():
    with pytest.raises(corpus.CorpusUnavailable):
        corpus.search_patentsview(
            QUERY, "k", opener=json_opener({"unexpected": []}), sleep=no_sleep
        )


def test_patentsview_records_missing_required_fields_are_skipped():
    result = corpus.search_patentsview(
        QUERY,
        "k",
        opener=json_opener(
            {"error": False, "patents": [{"patent_id": "1"}, "junk"]}
        ),
    )
    assert result.hits == []
    assert result.dropped == 2


def test_patentsview_reports_what_the_query_came_back_with():
    result = corpus.search_patentsview(
        QUERY, "k", opener=cassette_opener("patentsview-thermal")
    )
    assert result.terms == QUERY.terms
    assert result.relaxations == 0
    assert (result.matched, result.returned, result.dropped) == (3, 3, 0)


# ---------------------------------------------------------------------------
# USPTO Open Data Portal
#
# The ODP answers a bare space-joined ``q`` by matching ANY of its words,
# newest first (issue #1757), so the client sends a structured query and
# reports what each query actually came back with. ODP payloads are built
# with the ``uspto_app`` / ``uspto_page`` helpers in ``_ip_search_fixtures``.
# ---------------------------------------------------------------------------

USPTO_CASSETTE = load_cassette("uspto-odp-thermal")


def _sent(request) -> dict:
    return json.loads(request.data.decode("utf-8"))


def _sent_q(request) -> str:
    return _sent(request)["q"]


def _terms(n, prefix="t"):
    return query.SearchQuery(
        ident="q", label="", terms=tuple(f"{prefix}{i}" for i in range(n))
    )


def _query(text):
    [built] = query.build_queries(brief_features.features_from_query(text))
    return built


def test_uspto_request_is_a_post_with_the_key_header():
    seen = []
    corpus.search_uspto(
        QUERY, "odp-key", limit=3, opener=cassette_opener(
            "uspto-odp-thermal", record=seen
        )
    )
    req = seen[0]
    assert req.full_url == corpus.USPTO_ENDPOINT
    assert req.get_method() == "POST"
    assert req.get_header("X-api-key") == "odp-key"
    body = json.loads(req.data.decode("utf-8"))
    assert body["q"] == '"thermal" AND "compensation" AND "bridge"'
    assert body["pagination"] == {"offset": 0, "limit": 3}


@pytest.mark.parametrize(
    "text, expected",
    [
        (
            '"pressure sensor" NOT bridge',
            '"pressure" AND "sensor" AND "bridge"',
        ),
        (
            "pressure AND (sensor) OR title:gauge",
            '"pressure" AND "sensor" AND "title" AND "gauge"',
        ),
        ("AND-gate driver", '"and-gate" AND "driver"'),
    ],
)
def test_operator_like_query_input_cannot_change_the_uspto_query_structure(
    text, expected
):
    seen = []
    corpus.search_uspto(
        _query(text),
        "k",
        opener=cassette_opener("uspto-odp-thermal", record=seen),
    )
    assert _sent_q(seen[0]) == expected


@pytest.mark.parametrize(
    "entry, expected",
    [
        (
            "3.1 **AND-OR gate array.** The PLA AND-OR array is programmed.\n",
            '"and-or" AND "gate" AND "array" AND "pla" AND "programmed"',
        ),
        (
            '3.1 **Driver array.** A NOT gate and an OR gate (TTL) whose '
            'title: "sensor gauge" is programmed.\n',
            '"driver" AND "array" AND "gate" AND "gauge" AND "programmed" '
            'AND "sensor" AND "title" AND "ttl"',
        ),
    ],
)
def test_operator_like_brief_text_cannot_change_the_uspto_query_structure(
    entry, expected
):
    seen = []
    features = brief_features.parse_features(
        "---\ntitle: t\n---\n\n## §3 — Inventive features\n\n" + entry
    )
    corpus.search_uspto(
        query.build_queries(features)[0],
        "k",
        opener=cassette_opener("uspto-odp-thermal", record=seen),
    )
    sent = _sent_q(seen[0])
    assert sent == expected
    # Every term quoted, nothing between the quotes but the builder's ANDs.
    assert " AND ".join(f'"{t}"' for t in features[0].terms) == sent


def test_a_term_is_quoted_and_escaped_so_it_cannot_leave_its_quote():
    hostile = query.SearchQuery(
        ident="q", label="", terms=("AND", 'a"b', "x)y", "a\\b")
    )
    seen = []
    corpus.search_uspto(
        hostile, "k", opener=cassette_opener("uspto-odp-thermal", record=seen)
    )
    assert _sent_q(seen[0]) == '"AND" AND "a\\"b" AND "x)y" AND "a\\\\b"'


def test_uspto_maps_granted_and_published_records():
    hits = corpus.search_uspto(
        QUERY, "k", opener=cassette_opener("uspto-odp-thermal")
    ).hits
    assert [h.patent_number for h in hits] == ["US10555111", "US20220123456"]
    granted, published = hits
    assert granted.kind == "patent"
    assert granted.publication_date == "2020-02-04"
    assert granted.assignee == "Corvid Instruments Corp"
    assert granted.inventors == ["Lena Vasquez"]
    assert published.kind == "publication"
    assert published.inventors == ["Tomas Bergstrom"]
    assert published.assignee is None


def test_uspto_unknown_shape_degrades():
    with pytest.raises(corpus.CorpusUnavailable):
        corpus.search_uspto(
            QUERY, "k", opener=json_opener({"whatever": 1}), sleep=no_sleep
        )


def test_uspto_empty_result_set_is_not_an_error():
    hits = corpus.search_uspto(
        QUERY, "k", opener=json_opener({"count": 0})
    ).hits
    assert hits == []


# --- paging past records the client cannot use ----------------------------


def test_uspto_pages_past_records_it_cannot_use():
    first = uspto_page([uspto_app(""), uspto_app("")], count=4)
    second = uspto_page([uspto_app("10555111"), uspto_app("")], count=4)
    seen = []
    result = corpus.search_uspto(
        QUERY,
        "k",
        limit=2,
        opener=sequence_opener([first, second], record=seen),
    )
    assert [_sent(r)["pagination"] for r in seen] == [
        {"offset": 0, "limit": 2},
        {"offset": 2, "limit": 2},
    ]
    assert [h.patent_number for h in result.hits] == ["US10555111"]
    assert (result.matched, result.returned, result.dropped, result.pages) == (
        4,
        4,
        3,
        2,
    )


def test_uspto_stops_paging_once_enough_usable_records_are_in_hand():
    seen = []
    page = uspto_page(
        [uspto_app("10555111"), uspto_app("20220123456")], count=1000
    )
    result = corpus.search_uspto(
        QUERY, "k", limit=2, opener=sequence_opener([page], record=seen)
    )
    assert len(seen) == 1
    assert len(result.hits) == 2


def test_uspto_does_not_page_once_every_match_has_been_read():
    seen = []
    page = uspto_page([uspto_app("")], count=1)
    result = corpus.search_uspto(
        _terms(4),
        "k",
        opener=sequence_opener([page, USPTO_CASSETTE], record=seen),
    )
    # One match, read on the first page: paging cannot help, so the query
    # relaxes instead of asking for an offset past the only match.
    assert [_sent(r)["pagination"]["offset"] for r in seen] == [0, 0]
    assert result.relaxations == 1


def test_uspto_paging_is_bounded():
    seen = []
    page = uspto_page([uspto_app("") for _ in range(10)], count=238442)
    result = corpus.search_uspto(
        _terms(3), "k", opener=sequence_opener([page], record=seen)
    )
    # Three pages per term set, two term sets (three terms, then two).
    assert len(seen) == 6
    assert (result.pages, result.returned, result.dropped) == (3, 30, 30)


# --- relaxing a query that finds nothing usable ---------------------------


def test_uspto_relaxes_by_dropping_the_tail_when_nothing_usable_came_back():
    seen = []
    result = corpus.search_uspto(
        _terms(10),
        "k",
        opener=sequence_opener([b'{"count": 0}', USPTO_CASSETTE], record=seen),
    )
    assert [_sent_q(r) for r in seen] == [
        " AND ".join(f'"t{i}"' for i in range(10)),
        " AND ".join(f'"t{i}"' for i in range(5)),
    ]
    assert result.terms == _terms(10).terms[:5]
    assert result.relaxations == 1
    assert [h.patent_number for h in result.hits] == [
        "US10555111",
        "US20220123456",
    ]
    assert (result.matched, result.returned, result.dropped) == (2, 2, 0)


def test_uspto_does_not_relax_once_anything_usable_came_back():
    seen = []
    result = corpus.search_uspto(
        QUERY, "k", opener=cassette_opener("uspto-odp-thermal", record=seen)
    )
    assert len(seen) == 1
    assert result.terms == QUERY.terms
    assert result.relaxations == 0


def test_uspto_relaxes_a_record_set_that_is_entirely_unusable():
    seen = []
    result = corpus.search_uspto(
        _terms(4),
        "k",
        opener=sequence_opener(
            [uspto_page([uspto_app("") for _ in range(3)]), USPTO_CASSETTE],
            record=seen,
        ),
    )
    assert [_sent_q(r) for r in seen] == [
        '"t0" AND "t1" AND "t2" AND "t3"',
        '"t0" AND "t1"',
    ]
    assert result.relaxations == 1
    assert result.hits


def test_uspto_relaxes_no_further_than_two_terms():
    seen = []
    result = corpus.search_uspto(
        _terms(10), "k", opener=sequence_opener([b'{"count": 0}'], record=seen)
    )
    assert [len(_sent_q(r).split(" AND ")) for r in seen] == [10, 5, 3, 2]
    assert result.hits == []
    assert result.terms == ("t0", "t1")
    assert result.relaxations == 3


def test_uspto_two_term_query_is_never_relaxed():
    seen = []
    result = corpus.search_uspto(
        _terms(2), "k", opener=sequence_opener([b'{"count": 0}'], record=seen)
    )
    assert len(seen) == 1
    assert result.hits == []


# --- HTTP 404 "No matching records found" is a zero-result query -----------


def test_uspto_404_no_matching_records_is_zero_results_not_a_failure():
    result = corpus.search_uspto(
        QUERY, "k", opener=failing_opener(uspto_no_match)
    )
    assert result.hits == []
    assert (result.matched, result.returned, result.dropped) == (0, 0, 0)


def test_uspto_relaxes_after_a_404_no_match():
    def _first_404(request, timeout):
        if _sent_q(request) == '"thermal" AND "compensation" AND "bridge"':
            raise uspto_no_match()
        return USPTO_CASSETTE

    result = corpus.search_uspto(QUERY, "k", opener=_first_404)
    assert result.relaxations == 1
    assert result.terms == QUERY.terms[:2]
    assert len(result.hits) == 2


@pytest.mark.parametrize(
    "error",
    [
        http_error(400),
        http_error(401),
        http_error(403),
        http_error(404),
        http_error(404, body=b"<html>404 Not Found</html>"),
        http_error(429),
    ],
)
def test_uspto_other_client_failures_still_degrade(error):
    with pytest.raises(corpus.CorpusUnavailable) as exc:
        corpus.search_uspto(
            QUERY, "k", opener=raising_opener(error), sleep=no_sleep
        )
    assert not isinstance(exc.value, urllib.error.HTTPError)


def test_uspto_server_failure_still_degrades_after_retries():
    calls = {"n": 0}

    def _down(request, timeout):
        calls["n"] += 1
        raise http_error(500)

    with pytest.raises(corpus.CorpusUnavailable):
        corpus.search_uspto(QUERY, "k", opener=_down, sleep=no_sleep)
    assert calls["n"] == 3


def test_skill_doc_states_uspto_coverage_and_marks_it_unconfirmed():
    skill_md = Path(corpus.__file__).resolve().parents[1] / "SKILL.md"
    skill = skill_md.read_text(encoding="utf-8")
    section = skill.split("### What the USPTO search covers", 1)[1]
    section = section.split("\n## ", 1)[0]
    for statement in (
        "Every term is required",
        "unconfirmed",
        "titles",
        "relaxed",
        "No matching records found",
    ):
        assert statement in section


# ---------------------------------------------------------------------------
# Dispatch / multi-query aggregation
# ---------------------------------------------------------------------------


def test_search_rejects_an_unknown_corpus_by_degrading():
    with pytest.raises(corpus.CorpusUnavailable):
        corpus.search("espacenet", QUERY, "k")


def test_search_all_dedupes_and_records_which_queries_matched():
    queries = query.build_queries(
        brief_features.parse_features(
            "---\ntitle: t\n---\n\n## §3 — Inventive features\n\n"
            "3.1 **Alpha node.** alpha alpha alpha\n\n"
            "3.2 **Beta node.** beta beta beta\n"
        )
    )
    hits, query_map, warnings, outcomes = corpus.search_all(
        "patentsview",
        queries,
        "k",
        opener=cassette_opener("patentsview-thermal"),
    )
    # Same cassette for every query: three unique patents, each credited to
    # all three queries.
    assert len(hits) == 3
    assert warnings == []
    assert query_map["US10261234"] == ["3.1", "3.2", "union"]
    assert list(outcomes) == ["3.1", "3.2", "union"]
    assert outcomes["3.1"].terms == queries[0].terms
    assert outcomes["3.1"].hits[0].patent_number in query_map


def test_search_all_survives_a_partial_query_failure():
    calls = {"n": 0}

    def flaky(request, timeout):
        calls["n"] += 1
        if calls["n"] == 1:
            raise http_error(400)
        return cassette_opener("patentsview-thermal")(request, timeout)

    queries = query.build_queries(
        brief_features.parse_features(
            "---\ntitle: t\n---\n\n## §3 — Inventive features\n\n"
            "3.1 **Alpha node.** alpha alpha\n\n"
            "3.2 **Beta node.** beta beta\n"
        )
    )
    hits, _map, warnings, outcomes = corpus.search_all(
        "patentsview", queries, "k", opener=flaky, sleep=no_sleep
    )
    assert len(hits) == 3
    assert len(warnings) == 1
    # The failed query has no outcome to report; the survivors do.
    assert list(outcomes) == ["3.2", "union"]


def test_search_all_reraises_when_every_query_fails():
    queries = query.build_queries(
        brief_features.features_from_query("alpha beta gamma")
    )
    with pytest.raises(corpus.CorpusUnavailable):
        corpus.search_all(
            "patentsview",
            queries,
            "k",
            opener=raising_opener(http_error(500)),
            sleep=no_sleep,
        )


# ---------------------------------------------------------------------------
# Opt-in live smoke test (never runs by default)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    os.environ.get("ANVIL_IP_SEARCH_LIVE") != "1"
    or not corpus.resolve_api_key("patentsview"),
    reason=(
        "live corpus smoke test; set ANVIL_IP_SEARCH_LIVE=1 and "
        "PATENTSVIEW_API_KEY to opt in"
    ),
)
def test_live_patentsview_smoke():
    hits = corpus.search_patentsview(
        QUERY, corpus.resolve_api_key("patentsview"), limit=3
    ).hits
    assert all(h.patent_number.startswith("US") for h in hits)
