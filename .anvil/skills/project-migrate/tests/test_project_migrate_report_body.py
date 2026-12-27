"""Report-body thread contract for `anvil:project-migrate` (issue #1669).

``report.md`` is the anvil:report skill's fixed body filename — its
commands find a version by ``<thread>.{N}/report.md`` and its libs
default to that name — so a migration that renames it to ``<slug>.md``
silently disables the skill's critics (the grounding critic finds no
body and reports a clean result). The detector therefore treats
``report.md`` as a RETAINED body, the #382 precedent for ``deck.md`` and
``proposal.tex``, never as pre-#295 evidence:

- detection: a nested, BRIEF-bearing project whose thread holds
  ``report.md`` classifies ``FULLY_MIGRATED``;
- planning: a flat pre-nesting report thread gets the directory-nesting
  plan with ``report.md`` kept, and infers ``artifact_type: report``
  from the retained name the way deck and proposal threads do;
- apply + verify: the body survives with its name and verification
  passes.

Per the #58 packaging convention this filename is unique across the
``anvil/skills/*/tests/`` tree.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

from _fixtures import build_flat_report_thread  # noqa: E402
from _project_migrate_skill_lib import (  # noqa: E402
    detect,
    orchestrate,
    plan as plan_mod,
    verify,
)
from anvil.lib.testing import tree_hash as _tree_digest  # noqa: E402

Shape = detect.Shape
detect_shape = detect.detect_shape
inventory_project = detect.inventory_project
build_plan = plan_mod.build_plan


class TestReportBodyDetection(unittest.TestCase):
    def test_report_md_is_retained_not_skill_fixed(self) -> None:
        """The name lists are the whole fix: ``report.md`` moves from the
        pre-#295 evidence tuple to the retained allowlist."""
        self.assertNotIn("report.md", detect._SKILL_FIXED_BODY_FILENAMES)
        self.assertIn("report.md", detect._RETAINED_BODY_FILENAMES)

    def test_flat_report_thread_classifies_pre_283_classic(self) -> None:
        """No project BRIEF + flat version dirs → PRE_283_CLASSIC (the
        nesting is still owed)."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            self.assertEqual(detect_shape(project), Shape.PRE_283_CLASSIC)

    def test_report_md_observed_on_retained_body_surface(self) -> None:
        """Like ``deck.md`` (a ``.md`` retained body), ``report.md`` is
        seen by BOTH inventory surfaces: the ``*.md`` body list and the
        dedicated retained-body list the planner infers from."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            inv = inventory_project(project)
            self.assertEqual(len(inv.threads), 1)
            thread = inv.threads[0]
            self.assertEqual(thread.slug, "quarterly-report")
            self.assertIn("report.md", thread.body_filenames)
            self.assertEqual(
                thread.retained_body_filenames, ["report.md"]
            )

    def test_flat_report_thread_is_not_bare(self) -> None:
        """A retained body is anvil-recognized content: the thread takes
        the retained-body inference path, not the #408 bare path (same
        rule as a ``deck.md`` thread)."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            inv = inventory_project(project)
            self.assertFalse(inv.is_bare)

    def test_flat_report_thread_with_brief_classifies_post_283(self) -> None:
        """A BRIEF-bearing project with a flat report thread → POST_283
        (per-thread dispatch nests the flat thread)."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(
                Path(td), with_project_brief=True
            )
            self.assertEqual(
                detect_shape(project), Shape.POST_283_ANVIL_JSON
            )

    def test_nested_report_thread_classifies_fully_migrated(self) -> None:
        """Once nested under a project BRIEF, a ``report.md`` thread is
        fully migrated — ``report.md`` is not pre-#295 evidence."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            result = orchestrate.run(project, apply=True)
            self.assertTrue(result.success, result.report)
            self.assertEqual(
                detect_shape(project), Shape.FULLY_MIGRATED
            )


class TestFlatReportThreadPlan(unittest.TestCase):
    def test_nesting_renames_emitted(self) -> None:
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            plan = build_plan(project)
            self.assertEqual(len(plan.documents), 1)
            doc = plan.documents[0]
            self.assertEqual(doc.slug, "quarterly-report")
            targets = {
                str(r.target.relative_to(plan.project_dir))
                for r in doc.renames
            }
            self.assertIn(
                "quarterly-report/quarterly-report.1", targets
            )
            self.assertIn(
                "quarterly-report/quarterly-report.2", targets
            )

    def test_critic_sibling_renamed_alongside(self) -> None:
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            plan = build_plan(project)
            doc = plan.documents[0]
            targets = {
                str(r.target.relative_to(plan.project_dir))
                for r in doc.renames
            }
            self.assertIn(
                "quarterly-report/quarterly-report.1.review", targets
            )

    def test_report_md_body_is_kept(self) -> None:
        """No rename touches a ``report.md`` source, and nothing is
        renamed to the slug-echo ``<slug>.md``."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            plan = build_plan(project)
            doc = plan.documents[0]
            body_renames = [
                r for r in doc.renames if r.source.name == "report.md"
            ]
            self.assertEqual(body_renames, [])
            slug_echo_targets = [
                r for r in doc.renames
                if r.target.name == "quarterly-report.md"
            ]
            self.assertEqual(slug_echo_targets, [])
            # And the retained-body decision is surfaced as a note.
            self.assertTrue(
                any("report.md" in note and "retained" in note
                    for note in doc.notes),
                f"expected a retained-body note; got {doc.notes}",
            )

    def test_artifact_type_inferred_as_report(self) -> None:
        """The retained name identifies the owning skill: ``report.md``
        → ``report``, the way ``deck.md`` → ``deck``."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            plan = build_plan(project)
            doc = plan.documents[0]
            self.assertIsNotNone(doc.brief_merge)
            self.assertEqual(doc.brief_merge.artifact_type, "report")
            inference_notes = [
                n
                for n in doc.notes
                if "report.md" in n and "inferred as 'report'" in n
            ]
            self.assertEqual(
                len(inference_notes),
                1,
                f"expected one report inference note; got {doc.notes}",
            )

    def test_skill_stem_report_thread_keeps_body(self) -> None:
        """The skill-name stem (``report.N`` → slug = project name)
        nests the same way; the body keeps its name."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(
                Path(td), project_name="acme-q2", thread="report"
            )
            plan = build_plan(project)
            doc = plan.documents[0]
            self.assertEqual(doc.slug, "acme-q2")
            targets = {
                str(r.target.relative_to(plan.project_dir))
                for r in doc.renames
            }
            self.assertIn("acme-q2/acme-q2.1", targets)
            body_renames = [
                r for r in doc.renames if r.source.name == "report.md"
            ]
            self.assertEqual(body_renames, [])

    def test_post_283_flat_report_thread_nested_without_body_rename(
        self,
    ) -> None:
        """A flat report thread in a BRIEF-bearing project still gets the
        nesting plan (per-thread dispatch under POST_283), body kept."""
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(
                Path(td), with_project_brief=True
            )
            plan = build_plan(project)
            doc = plan.documents[0]
            targets = {
                str(r.target.relative_to(plan.project_dir))
                for r in doc.renames
            }
            self.assertIn(
                "quarterly-report/quarterly-report.1", targets
            )
            body_renames = [
                r for r in doc.renames if r.source.name == "report.md"
            ]
            self.assertEqual(body_renames, [])


class TestFlatReportThreadApply(unittest.TestCase):
    def test_apply_keeps_report_md_and_verifies(self) -> None:
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            result = orchestrate.run(project, apply=True)
            self.assertTrue(result.success, result.report)

            thread_dir = project / "quarterly-report"
            for n in (1, 2):
                version_dir = thread_dir / f"quarterly-report.{n}"
                self.assertTrue(
                    (version_dir / "report.md").is_file(),
                    f"report.md must keep its name in {version_dir}",
                )
                self.assertFalse(
                    (version_dir / "quarterly-report.md").exists()
                )
            self.assertFalse((project / "quarterly-report.1").exists())
            self.assertTrue(
                (thread_dir / "quarterly-report.1.review" / "review.md")
                .is_file()
            )

            self.assertEqual(
                detect_shape(project), Shape.FULLY_MIGRATED
            )
            vr = verify.verify_migration(project)
            self.assertTrue(vr.ok, vr.to_report())
            self.assertEqual(vr.stale_skill_fixed_bodies, [])

    def test_apply_preserves_link_to_previous_report_version(self) -> None:
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td), thread="report")
            previous_body = (project / "report.1" / "report.md").read_text(
                encoding="utf-8"
            )
            (project / "report.2" / "report.md").write_text(
                "[Previous version](../report.1/)\n", encoding="utf-8"
            )

            result = orchestrate.run(project, apply=True)
            self.assertTrue(result.success, result.report)

            migrated_body = project / "acme-q2" / "acme-q2.2" / "report.md"
            links = re.findall(
                r"\[Previous version\]\(([^)]+)\)",
                migrated_body.read_text(encoding="utf-8"),
            )
            self.assertEqual(links, ["../acme-q2.1/"])
            self.assertEqual(
                (migrated_body.parent / links[0] / "report.md").read_text(
                    encoding="utf-8"
                ),
                previous_body,
            )

    def test_apply_rewrites_nested_report_reference_to_flat_thread(self) -> None:
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td), thread="report")
            (project / "BRIEF.md").write_text(
                "---\n"
                "project: acme-q2\n"
                "audience: []\n"
                "hard_rules: []\n"
                "documents:\n"
                "  - slug: acme-q2\n"
                "    artifact_type: report\n"
                "  - slug: summary\n"
                "    artifact_type: report\n"
                "---\n\n# Project BRIEF\n",
                encoding="utf-8",
            )
            nested_body = project / "summary" / "summary.1" / "report.md"
            nested_body.parent.mkdir(parents=True)
            nested_body.write_text(
                "See report.1 for the figures.\n", encoding="utf-8"
            )

            result = orchestrate.run(project, apply=True)
            self.assertTrue(result.success, result.report)
            self.assertTrue(
                (project / "acme-q2" / "acme-q2.1" / "report.md").is_file()
            )
            self.assertEqual(
                nested_body.read_text(encoding="utf-8"),
                "See acme-q2.1 for the figures.\n",
            )
            self.assertFalse(nested_body.with_name("summary.md").exists())

    def test_apply_writes_report_artifact_type_into_brief(self) -> None:
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            result = orchestrate.run(project, apply=True)
            self.assertTrue(result.success, result.report)
            text = (project / "BRIEF.md").read_text(encoding="utf-8")
            self.assertIn("slug: quarterly-report", text)
            self.assertIn("artifact_type: report", text)

    def test_reapply_is_noop(self) -> None:
        with TemporaryDirectory() as td:
            project = build_flat_report_thread(Path(td))
            first = orchestrate.run(project, apply=True)
            self.assertTrue(first.success, first.report)
            after_first = _tree_digest(project)
            second = orchestrate.run(project, apply=True)
            self.assertTrue(second.success, second.report)
            self.assertIn("already in the fully-migrated shape", second.report)
            self.assertEqual(_tree_digest(project), after_first)


if __name__ == "__main__":
    unittest.main()
