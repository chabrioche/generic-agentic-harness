# Contributing

## Repository tree

The tree shows only the main files and folders.

```
.
├── AGENTS.md                      # Instructions for the default agent
├── README.md                      # Presentation of the project
├── CONTRIBUTING.md                # This file
├── LICENSE                        # Apache 2.0 license
├── agents/                        # The agents: one file per agent
├── skills/                        # The skills: one folder per skill
│   ├── project-memory/            # Keeps knowledge between sessions
│   └── test-driven-development/   # Proves that a change works
├── docs/                          # Specifications
├── tests/                         # Tests of the plugin
├── package.json                   # Plugin: description
├── hooks/                         # Plugin: gives the agents, the skills and AGENTS.md to each session
├── .opencode/                     # OpenCode: links and settings
└── .github/                       # Tests on GitHub and issue forms
```

OpenCode finds the agents and skills through the links in `.opencode/`.
When you add an agent or a skill, you do not need to change this folder.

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
permission:
  {
    "edit": "deny",
    "bash": { "git push *": "deny" }
  }
---

Instructions of the agent.
```

- Use only `name`, `description` and `permission` in the header.
- `permission` denies the tools that the role never needs. Do not list the tools that are allowed.
  - Write it as JSON, because the plugin reads it too.
  - Use the names of OpenCode 1: `edit`, `bash`, `task`, `question`. OpenCode 2 reads them too, but
    OpenCode 1 does not start with the names of OpenCode 2.
  - The last rule that matches wins: put `"*"` first, then the exceptions.
  - Do not write `"bash": "allow"`. It would replace a user's choice to be asked before each command.
- `name` is the file name without `.md`.
- Do not write a model in the file. Set it in `.opencode/opencode.json`.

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
- Put all the files that the skill needs in its folder. Use relative paths.
- A skill must work without network access.
- A skill must not mention or need another skill.

### License and author

- Add a `LICENSE.txt` file to the skill, with the name of the author.
- Copy content from other people only if its license allows it.
  Then add a credit in a `THIRD_PARTY_LICENSES.md` file in the skill.

## Tests

Run the tests after you change a file:

```sh
python3 -m unittest discover -s tests/repository -v
```

The tests do not need network access.
If a program is missing on your computer, the tests that need it are skipped.

### Tests on GitHub

GitHub runs these tests on each pull request.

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
They do not block a pull request.

## Plugin

This repository is also an OpenCode plugin. `package.json` describes it, and `hooks/opencode.mjs` gives
the agents, the skills and `AGENTS.md` to each session.

- **Update**: OpenCode 2 does it alone. In OpenCode 1, delete its folder in `~/.cache/opencode/packages`,
  then start again.
- **Remove**: remove the line from `opencode.json`.
- **Permissions**: the user's own settings win over those of the agents. In OpenCode 2, this includes the
  permissions that the user sets for all agents: a global `edit` rule replaces the one of the Analyzer.
- Do not use the plugin in a project that already has a copy of the harness, or in this
  repository: the rules would load twice.
- The plugin is not tested on Windows. OpenCode 2 calls its `setup` function, and OpenCode 1 calls `server`.

## Nested subagents

In a delivery loop, the Orchestrator calls the Builder and the Analyzer, and they can call the Helper.
OpenCode must allow three levels of agents. `.opencode/opencode.json` sets this for OpenCode 1, and so does
the plugin. In OpenCode 2, a plugin cannot: set `experimental.subagent_depth` to 3 in your `opencode.json`.

If it does not allow them, the harness still works: the default agent calls the Builder and the
Analyzer itself. If they cannot call the Helper, they do its work themselves.

## Symbolic links on Windows

The links in the tree are symbolic links. On Windows:

1. Turn on Developer Mode, or open the terminal as administrator.
2. Clone the repository with this command:

```sh
git clone -c core.symlinks=true https://github.com/chabrioche/harness-for-mistral-5.git
```
