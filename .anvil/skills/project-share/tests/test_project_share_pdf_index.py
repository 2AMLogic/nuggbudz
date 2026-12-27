"""Regression test for `anvil:project-share` issue #1661.

The recipient-facing index (`SHARE/EXPORT.md`) and the `--dry-run` report
must describe the package that is actually built. The collector
fingerprints every top-level PDF in the resolved version dir BEFORE the
planner applies `export.strip`, and both the dry-run and the index used
to read that raw inventory — so a PDF the author deliberately withheld
from a data-room export was left out of the package yet still named, with
its SHA-256, in the index the recipient reads.

The PDF lists follow the strip-filtered copy plan (``DocPlan.pdfs``).
Packaged PDFs carry hashes matching their archived bytes. A document
with no packaged PDFs has a note without filenames. Citation findings
for stripped PDFs retain details in the operator's report.
"""

from __future__ import annotations

import hashlib
import sys
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _project_share_skill_lib import config as config_mod  # noqa: E402
from _project_share_skill_lib import orchestrate  # noqa: E402
from _project_share_skill_lib import plan as plan_mod  # noqa: E402
from _share_fixtures import build_full_project  # noqa: E402

from anvil.lib.project_brief import load_project_brief_strict  # noqa: E402

NOW = datetime(2026, 12, 21, 12, 0, 0, tzinfo=timezone.utc)

KEPT_PDF = "deck.pdf"
WITHHELD_PDF = "internal-estimate.pdf"

_DECK_VDIR = Path("series-a-deck") / "series-a-deck.2"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _add_withheld_pdf(project: Path) -> None:
    """A second top-level PDF beside the deck's, holding internal content."""
    (project / _DECK_VDIR / WITHHELD_PDF).write_bytes(
        b"%PDF-1.4 internal estimate v2"
    )


def _withheld_hash(project: Path) -> str:
    return _sha256((project / _DECK_VDIR / WITHHELD_PDF).read_bytes())


def _strip_block(*extra: str) -> str:
    """An ``export:`` block carrying the default strip list plus ``extra``."""
    patterns = ", ".join(
        f'"{p}"' for p in (*config_mod.DEFAULT_STRIP, *extra)
    )
    return f"export:\n  strip: [{patterns}]\n"


class TestOnePdfWithheldByName(unittest.TestCase):
    """Two rendered PDFs on disk; one excluded from the export by name."""

    def _project(self, td: str) -> Path:
        project = build_full_project(
            Path(td), export_block=_strip_block(WITHHELD_PDF)
        )
        _add_withheld_pdf(project)
        return project

    def test_plan_reports_only_the_packaged_pdf(self) -> None:
        with TemporaryDirectory() as td:
            project = self._project(td)
            cfg = config_mod.load_export_config(project)
            brief = load_project_brief_strict(project)
            share_plan = plan_mod.build_plan(project, brief, cfg)
            deck = share_plan.docs[0]
            self.assertEqual(deck.slug, "series-a-deck")
            # The collector still reports everything on disk...
            self.assertEqual(
                [p.filename for p in deck.collection.pdfs],
                sorted([KEPT_PDF, WITHHELD_PDF]),
            )
            # ...but the reported selection is the filtered copy plan.
            self.assertEqual([p.filename for p in deck.pdfs], [KEPT_PDF])
            self.assertFalse(
                any(fp.source.name == WITHHELD_PDF for fp in deck.files)
            )

    def test_dry_run_lists_only_the_packaged_pdf(self) -> None:
        with TemporaryDirectory() as td:
            project = self._project(td)
            dropped = _withheld_hash(project)
            result = orchestrate.run(project, dry_run=True)
            self.assertTrue(result.success, result.report)
            self.assertIn(f"- PDF: `{KEPT_PDF}`", result.report)
            self.assertNotIn(WITHHELD_PDF, result.report)
            self.assertNotIn(dropped[:12], result.report)
            self.assertFalse((project / "SHARE").exists())

    def test_index_lists_only_the_packaged_pdf_with_its_hash(self) -> None:
        with TemporaryDirectory() as td:
            project = self._project(td)
            dropped = _withheld_hash(project)
            result = orchestrate.run(project, zip_output=True, now=NOW)
            self.assertTrue(result.success, result.report)

            share = project / "SHARE"
            deck_dir = share / "00-series-a-deck"
            # The package carries the kept PDF and nothing of the other.
            self.assertTrue((deck_dir / KEPT_PDF).is_file())
            self.assertFalse((deck_dir / WITHHELD_PDF).exists())

            # The index names the kept PDF with the hash of the archived
            # bytes — and never the withheld name or hash.
            archived = (deck_dir / KEPT_PDF).read_bytes()
            index = (share / "EXPORT.md").read_text(encoding="utf-8")
            self.assertNotIn(WITHHELD_PDF, index)
            self.assertNotIn(dropped, index)
            self.assertNotIn(dropped[:12], index)
            # The deck's own row carries its PDF with the hash of the
            # archived bytes — not the no-PDF placeholder.
            deck_row = next(
                line for line in index.splitlines() if line.startswith("| 00 |")
            )
            self.assertIn(f"`{KEPT_PDF}`", deck_row)
            self.assertIn(_sha256(archived), deck_row)
            self.assertNotIn("(no PDF included)", deck_row)

            # The zip tells the recipient the same story.
            assert result.apply_result is not None
            zip_path = result.apply_result.zip_path
            assert zip_path is not None
            with zipfile.ZipFile(zip_path) as zf:
                names = zf.namelist()
                zipped_index = zf.read("SHARE/EXPORT.md").decode("utf-8")
            self.assertIn("SHARE/00-series-a-deck/deck.pdf", names)
            self.assertFalse(any(WITHHELD_PDF in n for n in names))
            self.assertNotIn(WITHHELD_PDF, zipped_index)
            self.assertNotIn(dropped, zipped_index)

    def test_index_omits_stripped_pdf_details_from_citation_findings(self) -> None:
        with TemporaryDirectory() as td:
            project = self._project(td)
            source = _DECK_VDIR / "deck.md"
            citation = f"./{WITHHELD_PDF}"
            body = f"# Series A deck\n\nSee [the estimate]({citation}).\n"
            (project / source).write_text(body, encoding="utf-8")

            preview = orchestrate.run(project, dry_run=True, now=NOW)
            self.assertTrue(preview.success, preview.report)
            result = orchestrate.run(project, zip_output=True, now=NOW)
            self.assertTrue(result.success, result.report)
            details = (
                f"`{source}` cites `{citation}` -> "
                f"`{_DECK_VDIR / WITHHELD_PDF}`"
            )
            self.assertIn(details, preview.report)
            self.assertIn(details, result.report)

            assert result.apply_result is not None
            zip_path = result.apply_result.zip_path
            assert zip_path is not None
            index = (project / "SHARE" / "EXPORT.md").read_text(encoding="utf-8")
            self.assertIn(f"`{source}` cites a PDF omitted from this export", index)
            self.assertNotIn(WITHHELD_PDF, index)
            self.assertNotIn(_withheld_hash(project)[:12], index)
            with zipfile.ZipFile(zip_path) as zf:
                self.assertEqual(zf.read("SHARE/EXPORT.md").decode("utf-8"), index)
                self.assertEqual(
                    zf.read("SHARE/00-series-a-deck/deck.md").decode("utf-8"), body
                )


class TestAllPdfsExcluded(unittest.TestCase):
    """Every top-level PDF withheld by a pattern."""

    def _project(self, td: str) -> Path:
        project = build_full_project(Path(td), export_block=_strip_block("*.pdf"))
        _add_withheld_pdf(project)
        return project

    def test_dry_run_says_no_pdf_is_included(self) -> None:
        with TemporaryDirectory() as td:
            project = self._project(td)
            result = orchestrate.run(project, dry_run=True)
            self.assertTrue(result.success, result.report)
            self.assertNotIn("- PDF:", result.report)
            self.assertIn("no PDF included", result.report)
            self.assertNotIn(KEPT_PDF, result.report)
            self.assertNotIn(WITHHELD_PDF, result.report)
            self.assertFalse((project / "SHARE").exists())

    def test_index_says_no_pdf_is_included_and_names_nothing(self) -> None:
        with TemporaryDirectory() as td:
            project = self._project(td)
            deck_dir = project / _DECK_VDIR
            hashes = [
                _sha256((deck_dir / name).read_bytes())
                for name in (KEPT_PDF, WITHHELD_PDF)
            ]
            result = orchestrate.run(project, now=NOW)
            self.assertTrue(result.success, result.report)

            share = project / "SHARE"
            # The strip pattern is uniform: no PDF anywhere in the package.
            self.assertEqual(list(share.rglob("*.pdf")), [])

            index = (share / "EXPORT.md").read_text(encoding="utf-8")
            self.assertEqual(index.count("(no PDF included)"), 3)
            for name in (KEPT_PDF, WITHHELD_PDF, "market-analysis.pdf"):
                self.assertNotIn(name, index)
            for digest in hashes:
                self.assertNotIn(digest, index)
                self.assertNotIn(digest[:12], index)


class TestPackagedPdfsDerivedFromPlan(unittest.TestCase):
    def test_uninventoried_planned_pdf_is_still_fingerprinted(self) -> None:
        """A top-level PDF in the copy plan but absent from the
        collector's inventory is hashed on demand, so the index never
        omits a PDF the package carries."""
        with TemporaryDirectory() as td:
            project = build_full_project(Path(td))
            brief = load_project_brief_strict(project)
            share_plan = plan_mod.build_plan(
                project, brief, config_mod.ExportConfig()
            )
            deck = share_plan.docs[0]
            on_disk = (project / _DECK_VDIR / KEPT_PDF).read_bytes()
            deck.collection.pdfs = []
            pdfs = deck.pdfs
            self.assertEqual([p.filename for p in pdfs], [KEPT_PDF])
            self.assertEqual(pdfs[0].sha256, _sha256(on_disk))

    def test_only_top_level_version_dir_pdfs_are_reported(self) -> None:
        """A PDF inside an asset subdir or under ``refs/`` is not a
        rendered document PDF and is never reported (unchanged from before
        the fix)."""
        with TemporaryDirectory() as td:
            project = build_full_project(Path(td))
            (project / _DECK_VDIR / "exhibits" / "chart.pdf").write_bytes(
                b"%PDF-1.4 chart"
            )
            brief = load_project_brief_strict(project)
            share_plan = plan_mod.build_plan(
                project, brief, config_mod.ExportConfig()
            )
            deck, memo = share_plan.docs[0], share_plan.docs[1]
            self.assertEqual([p.filename for p in deck.pdfs], [KEPT_PDF])
            # The memo ships only ``refs/competitor-filing.pdf``.
            self.assertEqual(memo.pdfs, [])

    def test_failed_doc_reports_no_pdfs(self) -> None:
        with TemporaryDirectory() as td:
            project = build_full_project(Path(td))
            brief = load_project_brief_strict(project)
            share_plan = plan_mod.build_plan(
                project, brief, config_mod.ExportConfig()
            )
            memo = share_plan.docs[1]
            memo.collection.failure = "synthetic failure"
            self.assertTrue(memo.failed)
            self.assertEqual(memo.pdfs, [])


if __name__ == "__main__":
    unittest.main()
