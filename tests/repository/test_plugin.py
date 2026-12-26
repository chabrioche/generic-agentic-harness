"""Tests of the OpenCode plugin: its description, and what it adds to each session.

Run: python3 -m unittest discover -s tests/repository -v
"""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The Orchestrator calls the Builder and the Analyzer, which call the Helper.
LEVELS = 3


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Plugin(unittest.TestCase):
    def test_readme_installs_this_plugin(self):
        package = load("package.json")
        repository = package["repository"].removeprefix("github:")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f'"{package["name"]}@git+https://github.com/{repository}.git"', readme)

    def test_settings_allow_every_level_of_agents(self):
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
