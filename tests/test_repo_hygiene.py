from __future__ import annotations

from pathlib import Path
import re
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_PATTERNS = (
    re.compile(r"/home/[a-zA-Z0-9._-]+"),
    re.compile(r"/Users/[a-zA-Z0-9._-]+"),
)

SKIP_FILES = {Path(__file__).resolve()}
SKIP_DIRS = {".git", "__pycache__", ".venv"}


class TestRepoHygiene(unittest.TestCase):
    def test_no_personal_paths_or_skills_in_repo(self) -> None:
        violations: list[str] = []
        for path in REPO_ROOT.rglob("*"):
            if path.is_dir():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.resolve() in SKIP_FILES:
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for pattern in FORBIDDEN_PATTERNS:
                if match := pattern.search(content):
                    violations.append(f"{path.relative_to(REPO_ROOT)}: matched {match.group(0)!r}")

        self.assertEqual(violations, [], f"Personal data leaked into repo: {violations}")


if __name__ == "__main__":
    unittest.main()
