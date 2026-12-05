import tempfile
import unittest
from pathlib import Path

from dashboard.app import schema
from dashboard.app.cards import parse

CARD = """---
id: A-1
title: Do the thing
project: alpha
track: job
stage: {stage}
{extra}created: 2026-11-01
updated: 2026-11-02
---

# Do the thing

See lessons/lesson_x.md and [[lesson_y]].
"""


class SchemaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "projects/alpha"
        (self.project / "cards").mkdir(parents=True)
        (self.project / "lessons").mkdir()
        (self.project / "lessons/lesson_y.md").write_text("# y\n")
        (self.project / "spec.md").write_text("# a\n")

    def card(self, name, stage="jobs", extra=""):
        path = self.project / "cards" / name
        path.write_text(CARD.format(stage=stage, extra=extra))
        return path

    def test_migrate_fills_contract_and_lint_is_clean(self):
        open_card = self.card("a.md")
        met = self.card("b.md", stage="probing", extra="verdict: good-enough\n")
        totals = schema.migrate(self.root)
        self.assertEqual(totals["files changed"], 2)
        a, _, _ = schema.split(open_card.read_text())
        self.assertEqual((a["state"], a["verdict"], a["hypothesis"], a["evidence"]), ("paused", "open", "none", "none"))
        self.assertEqual(a["prior"], "lessons/lesson_x.md, lessons/lesson_y.md")
        b, _, _ = schema.split(met.read_text())
        self.assertEqual((b["state"], b["verdict"], b["hypothesis"], b["evidence"]), ("done", "met", "FILL", "FILL"))
        self.assertIn("original `verdict: good-enough`", met.read_text())
        parse(open_card.read_bytes(), "alpha")  # still a valid board card
        parse(met.read_bytes(), "alpha")
        problems = {p for _, p in schema.lint(self.root)}
        self.assertEqual(problems, {"unfilled hypothesis", "unfilled evidence"})
        self.assertEqual(schema.migrate(self.root)["files changed"], 0)  # idempotent

    def test_terminal_evidence_is_lifted_from_the_cards_own_section(self):
        path = self.card("a.md", stage="probing", extra="verdict: met\n")
        path.write_text(path.read_text() + "\n## Evidence\n\nJob 123 `--ref x`, receipt `receipts/123.json`; `volume_info.md`.\n\n## Notes\n`other/x.md`\n")
        schema.migrate(self.root)
        self.assertEqual(schema.split(path.read_text())[0]["evidence"], "receipts/123.json, volume_info.md")
        parse(path.read_bytes(), "alpha")

    def test_off_list_stage_is_normalized(self):
        path = self.card("a.md", stage="closed")
        self.assertIn(("projects/alpha/cards/a.md", "invalid stage"), schema.lint(self.root))
        schema.migrate(self.root)
        meta = schema.split(path.read_text())[0]
        self.assertEqual((meta["stage"], meta["state"]), ("parked", "done"))
        self.assertIn("original `stage: closed`", path.read_text())
        parse(path.read_bytes(), "alpha")

    def test_declared_state_is_kept_and_locks_are_skipped(self):
        kept = self.card("a.md", extra="state: working\n")
        locked = self.card("b.md")
        (self.project / ".locks/cards").mkdir(parents=True)
        (self.project / ".locks/cards/b.md.lock").write_text("{}")
        schema.migrate(self.root)
        self.assertEqual(schema.split(kept.read_text())[0]["state"], "working")
        self.assertNotIn("state", schema.split(locked.read_text())[0])

    def test_lint_flags_layout_and_terminal_without_evidence(self):
        (self.project / "01_run.py").write_text("")
        (self.project / "data.yaml").write_text("")
        self.card("a.md", extra="state: done\nhypothesis: none\nverdict: met\nevidence: none\nprior: none\n")
        found = schema.lint(self.root)
        self.assertIn(("projects/alpha/01_run.py", "outside layout"), found)
        self.assertIn(("projects/alpha/cards/a.md", "terminal verdict without evidence"), found)
        self.assertFalse(any("data.yaml" == p.split("/")[-1] for p, _ in found))

    def test_notebook_without_frontmatter_gets_one(self):
        (self.project / "focus").mkdir()
        notebook = self.project / "focus/F-001.md"
        notebook.write_text("# F-001: question\n")
        schema.migrate(self.root)
        meta, _, _ = schema.split(notebook.read_text())
        self.assertEqual((meta["state"], meta["hypothesis"]), ("paused", "FILL"))

    def test_index_is_generated_and_stable(self):
        self.card("a.md", extra="state: paused\nhypothesis: none\nverdict: open\nevidence: none\nprior: lessons/lesson_y.md\n")
        self.assertEqual(schema.index(self.root), (1, 1))
        text = (self.project / "INDEX.md").read_text()
        self.assertTrue(text.startswith(schema.GENERATED))
        self.assertIn("[A-1](cards/a.md)", text)
        self.assertIn("| 2026-11 | 1 | 1 |", text)
        schema.index(self.root)
        self.assertEqual(text, (self.project / "INDEX.md").read_text())


if __name__ == "__main__":
    unittest.main()
