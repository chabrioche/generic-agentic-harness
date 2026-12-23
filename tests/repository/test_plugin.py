"""Tests of the Claude Code plugin: its manifests, and the text its hook adds to each session.

Run: python3 -m unittest discover -s tests/repository -v
"""

import json
import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Claude Code keeps only a preview of a longer output. Its limit is 10,000: the rest is for a longer path.
MAX_CHARACTERS = 9500


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Plugin(unittest.TestCase):
    def setUp(self):
        self.plugin = load(".claude-plugin/plugin.json")
        self.marketplace = load(".claude-plugin/marketplace.json")

    def hook_output(self):
        [group] = load("hooks/hooks.json")["hooks"]["SessionStart"]
        [hook] = group["hooks"]
        done = subprocess.run(["sh", "-c", hook["command"]], capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(ROOT)})
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return done.stdout

    def test_marketplace_serves_this_plugin(self):
        [entry] = self.marketplace["plugins"]
        self.assertEqual((entry["name"], entry["source"]), (self.plugin["name"], "./"))

    def test_no_version(self):
        # Without a version, each commit is an update. A version would block updates until it changes.
        self.assertNotIn("version", self.plugin)
        self.assertNotIn("version", self.marketplace["plugins"][0])

    def test_readme_commands(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        name = self.plugin["name"]
        repository = self.plugin["repository"].removeprefix("https://github.com/")
        self.assertIn(f"claude plugin install {name} --marketplace {repository} --scope project", readme)
        self.assertIn(f"claude plugin uninstall {name}@{self.marketplace['name']} --scope project", readme)

    def test_hook_adds_the_rules(self):
        output = self.hook_output()
        self.assertIn((ROOT / "AGENTS.md").read_text(encoding="utf-8"), output)
        self.assertLessEqual(len(output), MAX_CHARACTERS)

    def test_hook_gives_the_folder_and_the_agent_names(self):
        output = self.hook_output()
        self.assertIn(f"Plugin folder: {ROOT}\n", output)
        for agent in (ROOT / "agents").glob("*.md"):
            self.assertIn(f"`{self.plugin['name']}:{agent.stem}`", output)


if __name__ == "__main__":
    unittest.main()
