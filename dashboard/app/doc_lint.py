"""Executable documentation contract checks for pytc-rdash and project specs.

Run from rdash/:

    python3 -m dashboard.app.doc_lint [--root .]
    python3 -m dashboard.app.doc_lint --spec /path/to/projects/<p>/spec.md
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable

from . import schema

REQUIRED_SPEC_SECTIONS: tuple[str, ...] = (
    "GOAL",
    "ENVIRONMENT",
    "DATA SPEC",
    "TASKS",
    "MILESTONES",
)
MILESTONE_TAGS: tuple[str, ...] = ("DONE", "CURRENT", "TODO", "BLOCKED")
DOC_BYTE_BUDGETS: dict[str, int] = {
    "standards.md": 6500,
    "CLAUDE.md": 1200,
}
CORE_DOCS: tuple[str, ...] = (
    "CLAUDE.md",
    "SKILL.md",
    "schema.md",
    "standards.md",
    "probe/SKILL.md",
    "probe/model-routing.md",
    "rloop/SKILL.md",
)
NO_RETIRED_DOCS: tuple[str, ...] = ("standards.md", "SKILL.md", "CLAUDE.md", "schema.md")

_FENCE_RE = re.compile(r"```.*?```", re.S)
_LINK_RE = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.M)
_RETIRED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("retired ops/ path", re.compile(r"(?<![A-Za-z0-9_-])ops/")),
    ("retired radd-task/radd-hypo reference", re.compile(r"\bradd-(?:task|hypo|\*)")),
)
_MILESTONE_ITEM_RE = re.compile(r"^(?:[-*]|\d+\.)\s+(.+?)\s*$")
_LEADING_TAG_RE = re.compile(
    r"^(?:\*\*|`)?\[?([A-Za-z][A-Za-z0-9_-]*)\]?(?:\*\*|`)?(?:\s*(?:[:\u2014\u2013-]|\s)|\s*$)"
)


def _strip_fences(text: str) -> str:
    return _FENCE_RE.sub("", text)


def slugify_heading(heading: str) -> str:
    """GitHub-compatible Markdown heading slug."""
    text = re.sub(r"`([^`]*)`", r"\1", heading)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"\s+", "-", text)
    return text.strip("-")


def heading_slugs(path: Path) -> set[str]:
    cleaned = _strip_fences(path.read_text(encoding="utf-8", errors="replace"))
    return {slugify_heading(m.group(2)) for m in _HEADING_RE.finditer(cleaned)}


def repo_doc_paths(root: Path) -> list[Path]:
    paths = [root / rel for rel in CORE_DOCS]
    skills_dir = root / "skills"
    if skills_dir.is_dir():
        paths.extend(sorted(skills_dir.glob("**/SKILL.md")))
    return paths


def lint_markdown_links(root: Path, docs: Iterable[Path] | None = None) -> list[str]:
    """Validate relative Markdown links and heading anchors across repo docs."""
    root = Path(root).resolve()
    findings: list[str] = []
    targets = list(docs) if docs is not None else repo_doc_paths(root)
    for doc in targets:
        doc = Path(doc)
        rel = doc.relative_to(root).as_posix() if doc.resolve().is_relative_to(root) else str(doc)
        if not doc.is_file():
            findings.append(f"{rel}: missing required document")
            continue
        cleaned = _strip_fences(doc.read_text(encoding="utf-8", errors="replace"))
        for match in _LINK_RE.finditer(cleaned):
            raw = match.group(2).strip().split()[0]
            if raw.startswith(("http://", "https://", "mailto:")):
                continue
            if raw.startswith("/"):
                findings.append(f"{rel}: root-relative link not allowed ({raw})")
                continue
            path_part, _, anchor = raw.partition("#")
            resolved = doc if not path_part else (doc.parent / path_part).resolve()
            if not resolved.is_relative_to(root):
                findings.append(f"{rel}: link escapes repository ({raw})")
                continue
            if not resolved.exists():
                findings.append(f"{rel}: broken link ({raw})")
                continue
            if anchor and resolved.is_file() and anchor not in heading_slugs(resolved):
                findings.append(f"{rel}: missing anchor #{anchor} in ({raw})")
    return findings


def _parse_frontmatter(text: str) -> dict[str, str] | None:
    meta, _, _ = schema.split(text)
    return meta


def lint_skill_frontmatter(root: Path) -> list[str]:
    """Check YAML frontmatter on skills/**/SKILL.md (name matches dir, non-empty description)."""
    root = Path(root).resolve()
    findings: list[str] = []
    skill_files = sorted((root / "skills").glob("**/SKILL.md"))
    if not skill_files:
        return ["skills/: no SKILL.md files found"]
    for path in skill_files:
        rel = path.relative_to(root).as_posix()
        meta = _parse_frontmatter(path.read_text(encoding="utf-8", errors="replace"))
        if meta is None:
            findings.append(f"{rel}: missing YAML frontmatter")
            continue
        expected_name = path.parent.name
        actual_name = meta.get("name", "").strip()
        if actual_name != expected_name:
            findings.append(
                f"{rel}: frontmatter name {actual_name!r} does not match directory {expected_name!r}"
            )
        if not meta.get("description", "").strip():
            findings.append(f"{rel}: frontmatter description is missing or empty")
    return findings


def parse_schema_doc(text: str) -> dict[str, set[str]]:
    """Extract LAYOUT, CARD_KEYS, SCHEMA_KEYS, STATES, and VERDICTS from schema.md."""
    layout: set[str] = set()
    layout_sec = re.search(r"^##\s+1\.\s+Layout\b(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if layout_sec:
        fence = re.search(r"```[^\n]*\n(.*?)```", layout_sec.group(1), re.S)
        if fence:
            for line in fence.group(1).splitlines():
                m = re.match(r"^[├└]──\s+([^\s#]+)", line.strip())
                if m:
                    layout.add(m.group(1).rstrip("/"))

    card_keys: set[str] = set()
    schema_keys: set[str] = set()
    states: set[str] = set()
    verdicts: set[str] = set()
    fm_sec = re.search(r"^##\s+2\.\s+Card and notebook frontmatter\b(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if fm_sec:
        for line in fm_sec.group(1).splitlines():
            stripped = line.strip()
            if not stripped.startswith("|") or stripped.startswith("|---") or stripped.startswith("| Key "):
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) < 3:
                continue
            keys = re.findall(r"`([a-z][a-z0-9_]*)`", cells[0])
            scope = cells[1].strip().lower()
            values = re.findall(r"`([^`]+)`", cells[2])
            if scope == "cards":
                card_keys.update(keys)
            elif scope == "both":
                schema_keys.update(keys)
                if keys == ["state"]:
                    states.update(values)
                elif keys == ["verdict"]:
                    verdicts.update(values)

    return {
        "LAYOUT": layout,
        "CARD_KEYS": card_keys,
        "SCHEMA_KEYS": schema_keys,
        "STATES": states,
        "VERDICTS": verdicts,
    }


def check_schema_parity(root: Path) -> list[str]:
    """Ensure schema.md constants match dashboard/app/schema.py exactly."""
    schema_doc = Path(root) / "schema.md"
    if not schema_doc.is_file():
        return ["schema.md: missing"]
    parsed = parse_schema_doc(schema_doc.read_text(encoding="utf-8", errors="replace"))
    expected = {
        "LAYOUT": set(schema.LAYOUT),
        "CARD_KEYS": set(schema.CARD_KEYS),
        "SCHEMA_KEYS": set(schema.SCHEMA_KEYS),
        "STATES": set(schema.STATES),
        "VERDICTS": set(schema.VERDICTS),
    }
    findings: list[str] = []
    for name, code_vals in expected.items():
        doc_vals = parsed[name]
        if doc_vals != code_vals:
            missing_in_doc = sorted(code_vals - doc_vals)
            extra_in_doc = sorted(doc_vals - code_vals)
            findings.append(
                f"schema.md parity mismatch for {name}: "
                f"missing_in_doc={missing_in_doc}, extra_in_doc={extra_in_doc}"
            )
    return findings


def lint_retired_instructions(root: Path, docs: Iterable[str] = NO_RETIRED_DOCS) -> list[str]:
    """Fail if retired ops/ or radd-task/radd-hypo instructions appear in active core docs."""
    root = Path(root)
    findings: list[str] = []
    for rel in docs:
        path = root / rel
        if not path.is_file():
            findings.append(f"{rel}: missing")
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, pattern in _RETIRED_PATTERNS:
                if pattern.search(line):
                    findings.append(f"{rel}:{lineno}: {label} ({line.strip()})")
    return findings


def lint_byte_budgets(root: Path, budgets: dict[str, int] | None = None) -> list[str]:
    """Enforce maximum file size budgets on core agent-facing documents."""
    root = Path(root)
    findings: list[str] = []
    for rel, limit in (budgets or DOC_BYTE_BUDGETS).items():
        path = root / rel
        if not path.is_file():
            findings.append(f"{rel}: missing")
            continue
        size = path.stat().st_size
        if size > limit:
            findings.append(f"{rel}: {size} bytes exceeds budget of {limit} bytes")
    return findings


def _extract_h2_sections(md: str) -> dict[str, str]:
    """Map normalized H2 section name -> raw body text (ignoring fenced blocks)."""
    sections: dict[str, list[str]] = {}
    current: str | None = None
    in_fence = False
    for line in md.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            if current is not None:
                sections[current].append(line)
            continue
        if not in_fence:
            m = re.match(r"^##\s+(.+?)\s*$", line)
            if m:
                raw_title = re.sub(r"^\d+\.\s*", "", m.group(1).strip()).upper()
                matched = None
                for req in REQUIRED_SPEC_SECTIONS:
                    if raw_title == req or re.match(rf"^{re.escape(req)}(?:\s|[:(\u2014\u2013-])", raw_title):
                        matched = req
                        break
                current = matched or raw_title
                sections.setdefault(current, [])
                continue
        if current is not None:
            sections[current].append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def validate_project_spec(md: str) -> list[str]:
    """Validate a project spec.md against standards.md's required sections and milestone tags.

    Requires H2 sections GOAL, ENVIRONMENT, DATA SPEC, TASKS, MILESTONES (each non-empty),
    and validates that milestone items under MILESTONES carry a tag in
    MILESTONE_TAGS (DONE, CURRENT, TODO, BLOCKED).
    """
    sections = _extract_h2_sections(md)
    findings: list[str] = []
    for req in REQUIRED_SPEC_SECTIONS:
        if req not in sections:
            findings.append(f"missing required section: {req}")
        elif not sections[req]:
            findings.append(f"empty required section: {req}")

    ms_body = sections.get("MILESTONES", "")
    if ms_body:
        has_rdash_fence = "```rdash-milestones" in ms_body
        body_no_fences = _strip_fences(ms_body)
        items = []
        for raw_line in body_no_fences.splitlines():
            m = _MILESTONE_ITEM_RE.match(raw_line.strip())
            if m:
                items.append(m.group(1))
        if not items and not has_rdash_fence:
            findings.append("MILESTONES section has no tagged milestone items")
        for item in items:
            tag_match = _LEADING_TAG_RE.match(item)
            if not tag_match:
                findings.append(f"milestone item missing status tag: {item!r}")
                continue
            raw_tag = tag_match.group(1)
            if raw_tag in MILESTONE_TAGS:
                continue
            if raw_tag.upper() in MILESTONE_TAGS:
                findings.append(
                    f"milestone tag {raw_tag!r} must be uppercase ({', '.join(MILESTONE_TAGS)})"
                )
            elif re.match(r"^(?:\*\*|`)?\[", item) or re.match(r"^(?:\*\*|`)[A-Za-z0-9_-]+(?:\*\*|`)", item) or raw_tag.isupper():
                findings.append(
                    f"invalid milestone tag {raw_tag!r} (expected one of {', '.join(MILESTONE_TAGS)})"
                )
            else:
                findings.append(f"milestone item missing status tag: {item!r}")

    return findings


def lint_repo(root: Path) -> list[str]:
    """Run all rdash repository documentation contract checks."""
    root = Path(root).resolve()
    findings: list[str] = []
    findings.extend(lint_markdown_links(root))
    findings.extend(lint_skill_frontmatter(root))
    findings.extend(check_schema_parity(root))
    findings.extend(lint_retired_instructions(root))
    findings.extend(lint_byte_budgets(root))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="doc_lint", description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=".", help="rdash repository root (default: .)")
    parser.add_argument("--spec", help="optional project spec.md path to validate")
    args = parser.parse_args(argv)
    if args.spec:
        spec_path = Path(args.spec)
        if not spec_path.is_file():
            print(f"{spec_path}: file not found", file=sys.stderr)
            return 1
        findings = validate_project_spec(spec_path.read_text(encoding="utf-8"))
    else:
        findings = lint_repo(Path(args.root))
    for item in findings:
        print(item)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
