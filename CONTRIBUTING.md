# Contributing

## Repository tree

The tree shows only the main files and folders.

```
.
├── AGENTS.md                      # Instructions for the default agent
├── CLAUDE.md -> AGENTS.md         # Link: Claude Code reads this name
├── README.md                      # Presentation of the project
├── CONTRIBUTING.md                # This file
├── LICENSE                        # MIT license
├── THIRD_PARTY_NOTICES.md         # Credits for the work of other people
├── agents/                        # The agents: one file per agent
├── skills/                        # The skills: one folder per skill
│   ├── methods-for-memory/        # Keeps knowledge between sessions
│   ├── tools-for-diagrams/        # Draws technical diagrams
│   └── tools-for-documentation/   # Word, PowerPoint, Excel and PDF files
├── docs/                          # Specifications
├── tests/                         # Tests of the skills
├── .claude-plugin/                # Plugin: description for Claude Code
├── package.json                   # Plugin: description for OpenCode
├── hooks/                         # Plugin: gives AGENTS.md to each session
├── .claude/                       # Claude Code: links and settings
├── .opencode/                     # OpenCode: links and settings
└── .github/                       # GitHub Copilot and VS Code: links, description of the plugin
```

Each tool finds the agents and skills through the links.
When you add an agent or a skill, you do not need to change the tool folders.

## Rules

- Write all files in English.
- Edit agents in `agents/` and skills in `skills/`. Do not edit them through the links.
- `AGENTS.md` must work in any project. Put the rules of this repository here, not in `AGENTS.md`.

## Agent format

An agent is one file: `agents/<agent-name>.md`.

```markdown
---
name: agent-name
description: What the agent does and when to use it.
---

Instructions of the agent.
```

- Use only `name` and `description` in the header. Other fields do not work in every tool.
- `name` is the file name without `.md`.
- Do not write a model in the file. The user chooses the model.

## Skill format

A skill is one folder with a `SKILL.md` file: `skills/<skill-name>/SKILL.md`.

```markdown
---
name: skill-name
description: What the skill does and when to use it.
---

Instructions of the skill.
```

- Use only `name` and `description` in the header.
- `name` is the folder name. Use only lowercase letters, digits and hyphens.
- Start the name with `guidelines-for-`, `tools-for-` or `methods-for-`.
  Use `methods-for-` when the skill adds a behaviour to the agent.
- Put all the files that the skill needs in its folder. Use relative paths.
- A skill must work without network access.
- A skill must not mention or need another skill.

### License and author

- Add a `LICENSE.txt` file to the skill.
- Add the author of the skill to `THIRD_PARTY_NOTICES.md`: a `## <skill-name>` title, then a line that
  starts with `Author:`.
- Copy content from other people only if its license allows it.
  Then add a credit in two files: `THIRD_PARTY_LICENSES.md` in the skill, and
  `THIRD_PARTY_NOTICES.md` at the root.

## Tests

Run the tests of a skill after you change it:

```sh
python3 -m unittest discover -s tests/tools-for-documentation -v
python3 -m unittest discover -s tests/tools-for-diagrams -v
```

The tests do not need network access.
If a program is missing on your computer, the tests that need it are skipped.

### Checks on GitHub

GitHub runs two checks on each pull request:

- **Repository**: agents, skills, links, licenses and JSON files follow the rules of this page.
- **Skills**: all the tests of the skills pass, and no test is skipped.

You can run the first check on your computer.
Run `git add` first, because the check reads only the files that Git knows:

```sh
python3 tests/repository/check_repository.py
```

If you change this check, run its tests too:

```sh
python3 -m unittest discover -s tests/repository -v
```

### Optional: SkillEvaluator

[SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator) is a tool from NVIDIA that looks for
quality and security problems in a skill.
You can use it when you add or change a skill.
You need Python 3.12, 3.13 or 3.14. Its first level (tier 1) is free and calls no AI model:

```sh
pip install skillevaluator
skillevaluator validate skills/<skill-name> --tiers 1 --no-llm
```

The tool writes its reports in a `reports/` folder. Do not commit this folder.

Read the results with care, because some alerts are wrong.
For example, it reports "reset state" in a diagram guide as an attack.
With version 1.5.0, `tools-for-diagrams` and `tools-for-documentation` do not pass.
This does not block a pull request.

## Plugin

This repository is also a plugin. It gives the agents, the skills and `AGENTS.md` to each session:

| Tool | Description of the plugin | What gives `AGENTS.md` |
| --- | --- | --- |
| Claude Code | `.claude-plugin/plugin.json` | `hooks/hooks.json` |
| Copilot CLI, VS Code | `.github/plugin/plugin.json` | `hooks/copilot.json` |
| OpenCode | `package.json` | `hooks/opencode.js` |

### For users

| Tool | Update | Remove |
| --- | --- | --- |
| Claude Code | `claude plugin update agentic-harness@chabrioche --scope project` | `claude plugin uninstall agentic-harness@chabrioche --scope project` |
| Copilot CLI | `copilot plugin update agentic-harness@chabrioche` | `copilot plugin uninstall agentic-harness@chabrioche` |
| OpenCode | Delete its folder in `~/.cache/opencode/packages`, then start again | Remove the line from `opencode.json` |
| VS Code | `Chat: Update Plugins` | In the list of plugins |

- Claude Code: you need version 2.1.292 or later. In a team, commit `.claude/settings.json`. Each
  person runs the install command once. To keep the plugin for yourself, use `--scope local`.
- Copilot CLI: to install in one project only, do not run the commands. Copy this into its
  `.github/copilot/settings.json`:

  ```json
  {
    "extraKnownMarketplaces": {
      "chabrioche": { "source": { "source": "github", "repo": "chabrioche/generic-agentic-harness" } }
    },
    "enabledPlugins": { "agentic-harness@chabrioche": true }
  }
  ```

- Do not use the plugin in a project that already has a copy of the harness, or in this
  repository: the rules would load twice.
- The plugin is not tested on Windows or in VS Code.

### For contributors

- Do not add a version to the two `plugin.json` files: without one, each commit on `main` is an update.
- Keep the text of the Claude Code hook under 9,500 characters: Claude Code cuts a text over 10,000.
- If you add an agent, add its name to `hooks/preamble.md`.
- Check the plugin with `claude plugin validate .`.

## Nested subagents

In a delivery loop, the Orchestrator calls the Builder and the Analyzer.
Your tool must allow an agent to call other agents:

| Tool | What to do |
| --- | --- |
| Claude Code | Nothing: it is allowed by default. |
| OpenCode | Nothing: `.opencode/opencode.json` allows it. |
| Copilot CLI | Nothing: it is allowed by default. |
| VS Code / Copilot | Turn on `chat.subagents.allowInvocationsFromSubagents`. |

If your tool does not allow it, the harness still works: the default agent calls the Builder and the
Analyzer itself.

## Symbolic links on Windows

The links in the tree are symbolic links. On Windows:

1. Turn on Developer Mode, or open the terminal as administrator.
2. Clone the repository with this command:

```sh
git clone -c core.symlinks=true https://github.com/chabrioche/generic-agentic-harness.git
```
