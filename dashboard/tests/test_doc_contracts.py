import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from dashboard.app import doc_lint

REPO_ROOT = Path(__file__).resolve().parents[2]

VALID_SPEC = """# Project: demo

## GOAL
Segment axons in 3D EM at 8 nm resolution.

## ENVIRONMENT
Code lives in `pytorch_connectomics`; runs on SLURM host `bc`.

## DATA SPEC
Input HDF5 dataset `"main"`, shape `(256, 1024, 1024)`, uint8, ZYX order.

## TASKS
| Script | Purpose | Status |
|---|---|---|
| `01_train.py` | Train baseline UNet | `CURRENT` |

## MILESTONES
- `DONE` Stage training volume and verify shape
- `CURRENT` Train baseline 3D UNet
- `TODO` Evaluate held-out VOI
- [BLOCKED] Wait for revised mask split
"""


class RepoDocContractTests(unittest.TestCase):
    def test_markdown_links_valid(self):
        self.assertEqual(doc_lint.lint_markdown_links(REPO_ROOT), [])

    def test_skill_frontmatter_valid(self):
        self.assertEqual(doc_lint.lint_skill_frontmatter(REPO_ROOT), [])

    def test_schema_doc_matches_schema_code(self):
        self.assertEqual(doc_lint.check_schema_parity(REPO_ROOT), [])

    def test_no_retired_ops_or_radd_instructions(self):
        self.assertEqual(doc_lint.lint_retired_instructions(REPO_ROOT), [])

    def test_core_doc_byte_budgets(self):
        self.assertEqual(doc_lint.lint_byte_budgets(REPO_ROOT), [])

    def test_cli_passes_on_repo(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = doc_lint.main(["--root", str(REPO_ROOT)])
        self.assertEqual(code, 0, buf.getvalue())


class DocLintUnitTests(unittest.TestCase):
    def test_link_checker_catches_broken_path_and_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "target.md").write_text("# Real Heading\n", encoding="utf-8")
            doc = root / "doc.md"
            doc.write_text(
                "[ok](target.md#real-heading)\n"
                "[missing](nope.md)\n"
                "[bad-anchor](target.md#missing-anchor)\n"
                "[root-rel](/concepts/soul)\n",
                encoding="utf-8",
            )
            findings = doc_lint.lint_markdown_links(root, docs=[doc])
            self.assertEqual(len(findings), 3, findings)

    def test_skill_frontmatter_catches_mismatched_name_and_empty_description(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill_dir = root / "skills/my-skill"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(
                "---\nname: wrong-name\ndescription:\n---\n# Skill\n",
                encoding="utf-8",
            )
            findings = doc_lint.lint_skill_frontmatter(root)
            self.assertEqual(len(findings), 2, findings)

    def test_schema_parity_catches_verdict_and_layout_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            text = (REPO_ROOT / "schema.md").read_text(encoding="utf-8")
            drifted = text.replace("`inconclusive`", "`maybe`").replace("├── lessons/", "├── archive/")
            (root / "schema.md").write_text(drifted, encoding="utf-8")
            findings = doc_lint.check_schema_parity(root)
            self.assertTrue(any("VERDICTS" in item for item in findings), findings)
            self.assertTrue(any("LAYOUT" in item for item in findings), findings)

    def test_retired_instructions_catches_ops_and_radd(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "standards.md").write_text("See ops/notes and radd-task.\n", encoding="utf-8")
            (root / "SKILL.md").write_text("Use radd-hypo here.\n", encoding="utf-8")
            findings = doc_lint.lint_retired_instructions(root, docs=("standards.md", "SKILL.md"))
            self.assertEqual(len(findings), 3, findings)

    def test_validate_project_spec_accepts_valid_spec(self):
        self.assertEqual(doc_lint.validate_project_spec(VALID_SPEC), [])

    def test_validate_project_spec_accepts_bold_numbered_milestones(self):
        spec = VALID_SPEC.replace(
            "- `DONE` Stage training volume and verify shape",
            "1. **DONE** — Stage training volume and verify shape",
        )
        self.assertEqual(doc_lint.validate_project_spec(spec), [])

    def test_validate_project_spec_flags_missing_and_empty_sections(self):
        incomplete = "# Project\n\n## GOAL\nTest.\n\n## ENVIRONMENT\n\n"
        findings = doc_lint.validate_project_spec(incomplete)
        self.assertIn("empty required section: ENVIRONMENT", findings)
        self.assertIn("missing required section: DATA SPEC", findings)
        self.assertIn("missing required section: TASKS", findings)
        self.assertIn("missing required section: MILESTONES", findings)

    def test_validate_project_spec_flags_invalid_or_missing_milestone_tags(self):
        bad = VALID_SPEC.replace("- `TODO` Evaluate held-out VOI", "- `WIP` Evaluate held-out VOI")
        bad += "- Untagged milestone item\n"
        findings = doc_lint.validate_project_spec(bad)
        self.assertTrue(any("invalid milestone tag 'WIP'" in item for item in findings), findings)
        self.assertTrue(any("missing status tag" in item for item in findings), findings)

    def test_validate_project_spec_ignores_headings_in_code_fences(self):
        fenced = "# Project\n\n```markdown\n## GOAL\n## ENVIRONMENT\n## DATA SPEC\n## TASKS\n## MILESTONES\n```\n"
        findings = doc_lint.validate_project_spec(fenced)
        self.assertEqual(len(findings), 5, findings)

    def test_cli_spec_validation_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.md"
            bad = Path(tmp) / "bad.md"
            good.write_text(VALID_SPEC, encoding="utf-8")
            bad.write_text("## GOAL\nOnly goal.\n", encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(doc_lint.main(["--spec", str(good)]), 0)
                self.assertEqual(doc_lint.main(["--spec", str(bad)]), 1)
            self.assertIn("missing required section: MILESTONES", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
