"""Tests of check_repository.py: each one breaks a small, correct repository in one way.

Run: python3 -m unittest discover -s tests/repository -v
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_repository  # noqa: E402

SKILL = "skills/tools-for-tests"
HEADER = "---\nname: {}\ndescription: Does a thing.\n---\n\nInstructions.\n"
CREDITS = "# Credits\n\n## tools-for-tests\n\nAuthor: [someone](https://example.com)\n"


class CheckRepository(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.git("init", "-q")
        self.write("AGENTS.md", "# Method\n")
        self.write("README.md", "# Sample\n")
        self.write("THIRD_PARTY_NOTICES.md", CREDITS)
        self.write("agents/.gitkeep", "")
        self.write("agents/helper.md", HEADER.format("helper"))
        self.write(f"{SKILL}/SKILL.md", HEADER.format("tools-for-tests"))
        self.write(f"{SKILL}/LICENSE.txt", "MIT\n")
        self.write(".claude/settings.json", "{}\n")
        for path, target in check_repository.LINKS.items():
            self.link(path, target)

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def link(self, path, target):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.unlink(missing_ok=True)
        file.symlink_to(target)

    def problems(self):
        self.git("add", "-A", "-f")
        return check_repository.Checker(self.root).run()

    def assert_problem(self, path, message):
        problems = self.problems()
        self.assertTrue(any(found.startswith(f"{path}: ") and message in found for found in problems),
                        f"no {message!r} on {path} in {problems}")

    def test_correct_repository(self):
        self.assertEqual(self.problems(), [])

    def test_real_files_in_tool_folders_are_allowed(self):
        self.write(".github/workflows/ci.yml", "name: CI\n")
        self.write(".github/ISSUE_TEMPLATE/bug.md", "---\nname: Bug\nabout: A bug\n---\n")
        self.write(".opencode/opencode.json", "{}\n")
        self.assertEqual(self.problems(), [])

    def test_skill_outside_skills(self):
        for path in ("other/SKILL.md", "SKILL.md", f"{SKILL}/nested/SKILL.md", ".claude/tools-for-x/SKILL.md"):
            with self.subTest(path):
                self.write(path, HEADER.format("other"))
                self.assert_problem(path, "a skill must be at")

    def test_folder_without_skill_file(self):
        self.write("skills/tools-for-nothing/notes.md", "Notes\n")
        self.assert_problem("skills/tools-for-nothing", "no SKILL.md")

    def test_loose_file_in_skills(self):
        self.write("skills/notes.md", "Notes\n")
        self.assert_problem("skills/notes.md", "one folder per skill")

    def test_agent_outside_agents(self):
        self.write("other/agents/helper.md", HEADER.format("helper"))
        self.assert_problem("other/agents/helper.md", "agents must be in agents/")

    def test_other_file_in_agents(self):
        for path in ("agents/notes.txt", "agents/team/helper.md"):
            with self.subTest(path):
                self.write(path, HEADER.format("helper"))
                self.assert_problem(path, "must hold only agent files")

    def test_no_agent_and_no_skill(self):
        (self.root / "agents/helper.md").unlink()
        (self.root / f"{SKILL}/SKILL.md").unlink()
        (self.root / f"{SKILL}/LICENSE.txt").unlink()
        self.assert_problem("agents", "no agent found")
        self.assert_problem("skills", "no skill found")

    def test_real_folder_instead_of_a_link(self):
        (self.root / ".github/agents").unlink()
        self.write(".github/agents/helper.md", HEADER.format("helper"))
        self.assert_problem(".github/agents", "must be a symbolic link")

    def test_wrong_link(self):
        self.link(".opencode/skills", "../agents")
        self.assert_problem(".opencode/skills", "links to ../agents")

    def test_broken_link(self):
        (self.root / "AGENTS.md").unlink()
        self.assert_problem("CLAUDE.md", "broken link")

    def test_file_deleted_but_still_tracked(self):
        self.git("add", "-A", "-f")
        (self.root / "agents/helper.md").unlink()
        self.assertIn("agents/helper.md: tracked by git, but missing from the folder",
                      check_repository.Checker(self.root).run())

    def test_header(self):
        cases = {
            "Instructions.\n": "must start with a frontmatter",
            "---\nname: helper\ndescription: Helps.\nmodel: opus\n---\n": "only name and description",
            "---\nname: helper\ndescription: Helps.\ntools:\n  - Read\n---\n": "only name and description",
            "---\nname: helper\n---\n": "only name and description",
            "---\nname: helper\ndescription:\n---\n": "the description is empty",
            HEADER.format("other"): "instead of 'helper'",
        }
        for text, message in cases.items():
            with self.subTest(message=message, text=text):
                self.write("agents/helper.md", text)
                self.assert_problem("agents/helper.md", message)

    def test_description_on_several_lines(self):
        self.write("agents/helper.md", "---\nname: helper\ndescription: >\n  Helps with\n  things.\n---\n")
        self.assertEqual(self.problems(), [])

    def test_agent_name_characters(self):
        self.write("agents/My_Helper.md", HEADER.format("My_Helper"))
        self.assert_problem("agents/My_Helper.md", "only lowercase letters")

    def test_skill_name(self):
        self.write("skills/other/SKILL.md", HEADER.format("another"))
        self.assert_problem("skills/other/SKILL.md", "instead of 'other'")
        self.assert_problem("skills/other", "must start with one of")

    def test_no_license(self):
        (self.root / f"{SKILL}/LICENSE.txt").unlink()
        self.assert_problem(SKILL, "no LICENSE.txt")

    def test_no_author(self):
        for credits in ("# Credits\n", CREDITS.replace("[someone](https://example.com)", ""),
                        CREDITS.replace("tools-for-tests", "tools-for-others")):
            with self.subTest(credits):
                self.write("THIRD_PARTY_NOTICES.md", credits)
                self.assert_problem("THIRD_PARTY_NOTICES.md", "the author of tools-for-tests")

    def test_invalid_json(self):
        self.write(".claude/settings.json", "{,}\n")
        self.assert_problem(".claude/settings.json", "invalid JSON")

    def test_broken_markdown_link(self):
        for link in ("missing.md", "../missing.md#part", "<missing file.md>"):
            with self.subTest(link):
                self.write("docs/page.md", f"See [this]({link}).\n")
                self.assert_problem("docs/page.md", "broken link")

    def test_valid_markdown_links(self):
        self.write("docs/a page.md", "# Page\n")
        self.write("docs/page.md", "[a](../README.md#sample) [b](a%20page.md) [c](#part) [d](https://example.com/x)\n"
                                   "[e](../agents) [f](/README.md) `[g](missing.md)`\n\n```\n[h](missing.md)\n```\n")
        self.write(f"{SKILL}/templates/page.md", "[example](missing.md)\n")
        self.assertEqual(self.problems(), [])

    def test_exit_code(self):
        script = check_repository.__file__
        self.problems()
        done = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (0, "The repository is consistent.\n"))
        self.write(".claude/settings.json", "{")
        done = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)
        self.assertIn("1 problem(s) found.", done.stdout)


if __name__ == "__main__":
    unittest.main()
