"""Programmatic fixtures for the `anvil:ip-search` suite (issue #957).

Two kinds of fixture live here:

- **Thread builders** — write a minimal but realistic thread on disk
  (``BRIEF.md`` with a ``§3 — Inventive features`` inventory, optional
  version dirs / critic siblings so write-scope tests have something
  immutable to aim at). Two brief shapes ship: ``BRIEF_TEXT``, the
  provisional numbered ``3.1``/``3.2`` entries, and ``INTAKE_BRIEF_TEXT``,
  the ``ip-uspto-intake`` bullet list under ``## 3. Key inventive
  features``.
- **Cassette openers** — a fake ``opener`` (``(Request, timeout) -> bytes``)
  that returns recorded corpus JSON from ``tests/cassettes/`` instead of
  touching the network. Every corpus test in this suite goes through one;
  there is no live-network path in the default run.
"""

from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path
from typing import Callable, Iterable, List, Optional

CASSETTES = Path(__file__).resolve().parent / "cassettes"


# ---------------------------------------------------------------------------
# Thread builders
# ---------------------------------------------------------------------------

BRIEF_TEXT = """---
title: Passive Thermal Compensation Network for a Piezoresistive Pressure Sensor
inventors:
  - Dana R. Okoye
artifact_type: ip-uspto-provisional
---

# Inventor Brief — Passive Thermal Compensation

## §1 — Problem

Piezoresistive MEMS pressure sensors drift with temperature.

## §2 — Prior approaches (do NOT admit as prior art in the spec Background)

- Digital compensation with a microcontroller and a lookup table.

## §3 — Inventive features (the disclosure denominator)

3.1 **Split-path excitation network.** The bridge supply is divided into a
constant-current leg and a proportional-to-absolute-temperature (PTAT) leg
whose ratio is set by a single ratio resistor.

3.2 **Self-referencing offset-cancellation node.** A compensation tap is
taken from the midpoint of a matched dummy half-bridge fabricated on the
same die, adjacent to the sense bridge.

## §4 — Embodiments

4.1 **Discrete-resistor embodiment.** All compensation elements are
discrete surface-mount thin-film resistors.
"""


INTAKE_BRIEF_TEXT = """---
thread: acme-widget
title: Passive thermal compensation network for a piezoresistive pressure sensor
---

## 1. Problem statement
Piezoresistive pressure sensors drift with temperature.

## 3. Key inventive features
- Split-path excitation network: the bridge supply is divided into a constant-current leg and a PTAT leg. It cancels span drift without firmware.
- Self-referencing offset node: a tap from a matched dummy half-bridge is summed into the output. It removes offset drift without a trim.
- Single trim-once span resistor: one thin-film resistor sets span at room temperature. No temperature soak is needed.

## 5. Ranges and alternatives
- 0.4 to 1.2 PTAT-to-constant-current ratio; preferred 0.7.
"""


def make_thread(
    root: Path, slug: str = "acme-widget-prov", brief: Optional[str] = None
) -> Path:
    """Create ``<root>/<slug>/`` with a BRIEF.md and return the thread dir."""

    thread = Path(root) / slug
    thread.mkdir(parents=True, exist_ok=True)
    (thread / "BRIEF.md").write_text(
        BRIEF_TEXT if brief is None else brief, encoding="utf-8"
    )
    return thread


def make_version_dir(root: Path, slug: str = "acme-widget-prov", n: int = 1) -> Path:
    """Create an immutable version dir ``<root>/<slug>.{n}/``."""

    version = Path(root) / f"{slug}.{n}"
    version.mkdir(parents=True, exist_ok=True)
    (version / "spec.tex").write_text("% spec\n", encoding="utf-8")
    return version


def make_critic_sibling(
    root: Path, slug: str = "acme-widget-prov", n: int = 1, tag: str = "priorart"
) -> Path:
    """Create an immutable critic sibling ``<root>/<slug>.{n}.<tag>/``."""

    sibling = Path(root) / f"{slug}.{n}.{tag}"
    sibling.mkdir(parents=True, exist_ok=True)
    return sibling


# ---------------------------------------------------------------------------
# Cassette openers
# ---------------------------------------------------------------------------


def load_cassette(name: str) -> bytes:
    """Read a recorded corpus response by filename stem."""

    return (CASSETTES / f"{name}.json").read_bytes()


def cassette_opener(name: str, record: Optional[List] = None) -> Callable:
    """Opener that always returns cassette ``name``.

    ``record`` (when given) collects each ``urllib.request.Request`` the
    code under test built, so a test can assert on the URL, headers, and
    body without any network.
    """

    payload = load_cassette(name)

    def _opener(request, timeout):  # noqa: ANN001 - fake opener signature
        if record is not None:
            record.append(request)
        return payload

    return _opener


def sequence_opener(
    payloads: Iterable[bytes], record: Optional[List] = None
) -> Callable:
    """Opener returning each payload in turn (last one repeats).

    ``record`` (when given) collects each request, as for
    :func:`cassette_opener`, so a test can assert on the order of a
    relaxed or paged query sequence.
    """

    items = list(payloads)

    def _opener(request, timeout):  # noqa: ANN001
        if record is not None:
            record.append(request)
        return items.pop(0) if len(items) > 1 else items[0]

    return _opener


def raising_opener(exc: BaseException) -> Callable:
    """Opener that always raises ``exc`` (transport / auth failures)."""

    def _opener(request, timeout):  # noqa: ANN001
        raise exc

    return _opener


def failing_opener(make_error: Callable[[], BaseException]) -> Callable:
    """Opener raising a fresh ``make_error()`` on every call.

    An ``HTTPError`` body can be read once, as on a real socket, so an
    error that is raised more than once has to be built each time.
    """

    def _opener(request, timeout):  # noqa: ANN001
        raise make_error()

    return _opener


def http_error(
    code: int,
    url: str = "https://example.invalid/",
    body: bytes = b"",
) -> urllib.error.HTTPError:
    """Build an ``HTTPError`` with ``code`` and ``body`` for failure tests."""

    return urllib.error.HTTPError(url, code, "test", {}, io.BytesIO(body))


def fixed_opener(respond) -> Callable:
    """Opener asking ``respond(request) -> bytes`` for every payload.

    The seam for a corpus whose answer depends on the request — a strict
    query with nothing usable, a relaxed one with results.
    """

    def _opener(request, timeout):  # noqa: ANN001
        return respond(request)

    return _opener


def raw_opener(payload: bytes) -> Callable:
    """Opener returning arbitrary bytes (malformed-response tests)."""

    def _opener(request, timeout):  # noqa: ANN001
        return payload

    return _opener


def json_opener(payload: dict) -> Callable:
    """Opener returning ``payload`` serialized as JSON."""

    return raw_opener(json.dumps(payload).encode("utf-8"))


# ---------------------------------------------------------------------------
# USPTO ODP payload builders
#
# The ODP answers a bare space-joined ``q`` by matching ANY of its words,
# newest first (issue #1757), and many of those records are unpublished
# applications with no patent or publication number. ``uspto_app("")`` is
# such a record: one the client must drop.
# ---------------------------------------------------------------------------

def uspto_no_match() -> urllib.error.HTTPError:
    """The ODP's answer to a query with nothing behind it."""

    return http_error(
        404, body=b'{"message": "No matching records found."}'
    )

USPTO_TITLE = "Passive thermal compensation network"


def uspto_app(number: str = "", title: str = USPTO_TITLE) -> dict:
    """One ODP application record; an empty ``number`` is unpublished."""

    meta = {"inventionTitle": title, "filingDate": "2020-01-01"}
    if number:
        meta["patentNumber"] = number
    return {"applicationMetaData": meta}


def uspto_page(records: List, count: Optional[int] = None) -> bytes:
    """An ODP search page; ``count`` defaults to the number of records."""

    return json.dumps(
        {
            "count": len(records) if count is None else count,
            "patentFileWrapperDataBag": records,
        }
    ).encode("utf-8")


def uspto_terms(request) -> int:
    """How many terms the structured ``q`` of ``request`` requires."""

    q = json.loads(request.data.decode("utf-8"))["q"]
    return len(q.split(" AND "))


def strict_uspto_opener(seen: Optional[List] = None, usable_after: int = 5):
    """An ODP with nothing usable above ``usable_after`` terms.

    A longer query gets one unusable record back, so the client has to
    relax it; a shorter one gets the ``uspto-odp-thermal`` cassette.
    """

    usable = load_cassette("uspto-odp-thermal")

    def _opener(request, timeout):  # noqa: ANN001
        if seen is not None:
            seen.append(request)
        if uspto_terms(request) > usable_after:
            return uspto_page([uspto_app()])
        return usable

    return _opener


def no_sleep(_seconds: float) -> None:
    """Drop-in for ``time.sleep`` so retry tests do not actually wait."""


def fixed_clock() -> float:
    """A frozen epoch (2026-01-15T00:00:00Z) for deterministic dates."""

    return 1768435200.0


__all__ = [
    "BRIEF_TEXT",
    "CASSETTES",
    "INTAKE_BRIEF_TEXT",
    "USPTO_TITLE",
    "cassette_opener",
    "failing_opener",
    "fixed_clock",
    "fixed_opener",
    "http_error",
    "json_opener",
    "load_cassette",
    "make_critic_sibling",
    "make_thread",
    "make_version_dir",
    "no_sleep",
    "raising_opener",
    "raw_opener",
    "sequence_opener",
    "strict_uspto_opener",
    "uspto_app",
    "uspto_no_match",
    "uspto_page",
    "uspto_terms",
]
