"""Tests of the OpenCode plugin: its description, and what it adds to each session.

Run: python3 -m unittest discover -s tests/repository -v
"""

import json
import shutil
import subprocess
import unittest
from fnmatch import fnmatchcase
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# The Orchestrator calls the Builder and the Analyzer, which call the Helper.
LEVELS = 3


# The subagents that each one may call.
CALLS = {"analyzer": {"helper"}, "builder": {"helper"}, "orchestrator": {"analyzer", "builder"}, "helper": set()}
GIT = ("commit", "push", "stash", "reset", "restore", "checkout", "switch")


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Plugin(unittest.TestCase):
    def test_readme_installs_this_plugin(self):
        package = load("package.json")
        repository = package["repository"].removeprefix("github:")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f'"{package["name"]}@git+https://github.com/{repository}.git"', readme)
        self.assertIn(f'"plugins": ["github:{repository}#main"]', readme)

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

    def check_permissions(self, name, rules, shell, subagent):
        """Checks the rules of an agent, as (tool, pattern, effect). The last one that matches wins."""
        def effect(tool, text):
            return [found for key, pattern, found in rules if key == tool and fnmatchcase(text, pattern)][-1:]
        self.assertEqual(effect("edit", "a.py"), [] if name == "builder" else ["deny"])
        self.assertEqual(effect("question", "*"), ["deny"])
        for other in (*CALLS, "general"):
            self.assertEqual(effect(subagent, other), ["allow" if other in CALLS[name] else "deny"], (name, other))
        for command in GIT:
            self.assertEqual(effect(shell, f"git {command} x"), ["deny"])
        for command in ("git diff", "git log --oneline", "npm test"):
            self.assertEqual(effect(shell, command), [], "a rule would replace the user's own choice")

    def run_plugin(self, script):
        script = "const plugin = (await import(process.argv[1])).default\n" + script
        main = (ROOT / load("package.json")["exports"]["."]).as_uri()
        done = subprocess.run(["node", "--input-type=module", "-e", script, main], capture_output=True, text=True,
                              encoding="utf-8")
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        return json.loads(done.stdout)

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_opencode_1_gets_the_agents_the_skills_and_the_rules(self):
        config = self.run_plugin("""
            const config = {
              instructions: ["mine.md"],
              agent: { builder: { model: "mine", permission: { webfetch: "ask" } }, helper: { permission: { edit: "ask" } } },
            }
            await (await plugin.server()).config(config)
            console.log(JSON.stringify(config))
        """)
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
        self.assertEqual(config["agent"]["builder"]["permission"].pop("webfetch"), "ask")
        self.assertEqual(config["agent"]["helper"]["permission"]["edit"], "ask")
        config["agent"]["helper"]["permission"]["edit"] = "deny"
        for name, agent in config["agent"].items():
            rules = [(tool, pattern, effect) for tool, value in agent["permission"].items()
                     for pattern, effect in (value.items() if isinstance(value, dict) else [("*", value)])]
            self.check_permissions(name, rules, "bash", "task")

    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_opencode_2_gets_the_agents_the_skills_and_the_rules(self):
        result = self.run_plugin("""
            const base = { action: "*", resource: "*", effect: "allow" }
            const agents = { builder: { mode: "primary", model: "mine", description: "mine", permissions: [base] } }
            const skills = {}
            const event = { system: [] }
            await plugin.setup({
              agent: { transform: async (edit) => edit({ update: (id, change) => change(agents[id] ??= {}) }) },
              skill: { transform: async (edit) => edit({ get: (id) => skills[id], add: (skill) => skills[skill.id] = skill }) },
              session: { hook: async (name, add) => name === "context" && add(event) },
            })
            console.log(JSON.stringify({ id: plugin.id, agents, skills, system: event.system }))
        """)
        self.assertEqual(result["id"], load("package.json")["name"])
        self.assertEqual(set(result["agents"]), {agent.stem for agent in (ROOT / "agents").glob("*.md")})
        for name, agent in result["agents"].items():
            self.assertEqual(agent["mode"], "subagent")
            self.assertTrue((ROOT / f"agents/{name}.md").read_text(encoding="utf-8").endswith(agent["system"] + "\n"))
            rules = [(rule["action"], rule["resource"], rule["effect"]) for rule in agent["permissions"]]
            self.check_permissions(name, rules, "shell", "subagent")
        self.assertEqual(result["agents"]["builder"]["permissions"][0], {"action": "*", "resource": "*", "effect": "allow"})
        self.assertEqual(result["agents"]["builder"]["model"], "mine")
        self.assertEqual(result["agents"]["builder"]["description"], "mine")
        self.assertNotIn("model", result["agents"]["analyzer"])
        self.assertEqual(set(result["skills"]), {skill.name for skill in (ROOT / "skills").iterdir()})
        for name, skill in result["skills"].items():
            self.assertEqual(skill["path"], str(ROOT / "skills" / name / "SKILL.md"))
            self.assertNotIn('"', skill["description"][:1])
        [part] = result["system"]
        self.assertIn((ROOT / "AGENTS.md").read_text(encoding="utf-8"), part["text"])


if __name__ == "__main__":
    unittest.main()
