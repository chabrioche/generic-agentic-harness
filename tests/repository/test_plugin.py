"""Tests of the plugin: its manifests, and what it adds to each session in each tool.

Run: python3 -m unittest discover -s tests/repository -v
"""

import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# Claude Code keeps only a preview of a longer output. Its limit is 10,000: the rest is for a longer path.
MAX_CHARACTERS = 9500
# The Orchestrator calls the Builder and the Analyzer, which call the Helper.
LEVELS = 3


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

    def test_copilot_has_the_same_description(self):
        self.assertEqual(load(".github/plugin/plugin.json"), {**self.plugin, "hooks": "./hooks/copilot.json"})

    def test_no_version(self):
        # Without a version, each commit is an update. A version would block updates until it changes.
        self.assertNotIn("version", self.plugin)
        self.assertNotIn("version", self.marketplace["plugins"][0])

    def test_readme_commands(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        name, marketplace, url = self.plugin["name"], self.marketplace["name"], self.plugin["repository"]
        repository = url.removeprefix("https://github.com/")
        self.assertIn(f"claude plugin install {name} --marketplace {repository} --scope project", readme)
        self.assertIn(f"copilot plugin marketplace add {repository}\n", readme)
        self.assertIn(f"copilot plugin install {name}@{marketplace}\n", readme)
        self.assertIn(f'"{load("package.json")["name"]}@git+{url}.git"', readme)

    def test_hook_adds_the_rules(self):
        output = self.hook_output()
        self.assertIn((ROOT / "AGENTS.md").read_text(encoding="utf-8"), output)
        self.assertLessEqual(len(output), MAX_CHARACTERS)

    def test_hook_gives_the_folder_and_the_agent_names(self):
        output = self.hook_output()
        self.assertIn(f"Plugin folder: {ROOT}\n", output)
        for agent in (ROOT / "agents").glob("*.md"):
            self.assertIn(f"`{self.plugin['name']}:{agent.stem}`", output)

    def test_copilot_gets_the_same_text_as_json(self):
        [hook] = load("hooks/copilot.json")["hooks"]["sessionStart"]
        done = subprocess.run(["bash", "-c", hook["bash"]], capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "COPILOT_PLUGIN_ROOT": str(ROOT)})
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(json.loads(done.stdout), {"additionalContext": self.hook_output()})

    def test_settings_allow_every_level_of_agents(self):
        self.assertEqual(load(".claude/settings.json")["env"]["CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"], str(LEVELS))
        opencode = load(".opencode/opencode.json")
        # OpenCode v1 reads the first setting, v2 the second.
        self.assertEqual(opencode["subagent_depth"], LEVELS)
        self.assertEqual(opencode["experimental"]["subagent_depth"], LEVELS)

    def test_opencode_settings_cover_every_agent(self):
        agents = load(".opencode/opencode.json")["agents"]
        self.assertEqual(set(agents), {agent.stem for agent in (ROOT / "agents").glob("*.md")})
        for agent in agents.values():
            self.assertEqual(agent["mode"], "subagent")
            self.assertIn("model", agent)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_opencode_gets_the_agents_the_skills_and_the_rules(self):
        script = """
            const plugin = await import(process.argv[1])
            const config = { instructions: ["mine.md"], agent: { builder: { model: "mine" } } }
            await (await plugin.AgenticHarness()).config(config)
            console.log(JSON.stringify(config))
        """
        main = (ROOT / load("package.json")["main"]).as_uri()
        done = subprocess.run(["node", "--input-type=module", "-e", script, main], capture_output=True, text=True,
                              encoding="utf-8")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        config = json.loads(done.stdout)
        self.assertEqual(config["instructions"], ["mine.md", str(ROOT / "AGENTS.md")])
        self.assertEqual(config["skills"], {"paths": [str(ROOT / "skills")]})
        self.assertEqual(config["subagent_depth"], LEVELS)
        self.assertEqual(set(config["agent"]), {agent.stem for agent in (ROOT / "agents").glob("*.md")})
        self.assertEqual(config["agent"]["builder"]["model"], "mine")
        for name, agent in config["agent"].items():
            text = (ROOT / f"agents/{name}.md").read_text(encoding="utf-8")
            self.assertIn(f"\ndescription: {agent['description']}\n", text)
            self.assertTrue(text.endswith(agent["prompt"] + "\n"))
            self.assertEqual(agent["mode"], "subagent")


if __name__ == "__main__":
    unittest.main()
