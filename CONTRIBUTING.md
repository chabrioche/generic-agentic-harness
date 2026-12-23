# Contributing

## Repository tree

The tree shows the folders and the main files. The comments say what the other files are.

```
.
├── AGENTS.md                      # Instructions for the default agent
├── CLAUDE.md -> AGENTS.md         # Link: Claude Code reads this name
├── README.md                      # Presentation of the project
├── CONTRIBUTING.md                # This file
├── LICENSE                        # MIT license
├── THIRD_PARTY_NOTICES.md         # Credits for the work of other people
├── .gitignore
│
├── agents/                        # The agents: edit them here
│   ├── analyzer.md                # Explains, plans and reviews
│   ├── builder.md                 # Does one task of a plan
│   └── orchestrator.md            # Runs the delivery loop
│
├── skills/                        # The skills: edit them here
│   ├── methods-for-memory/        # Keeps knowledge between sessions
│   │   ├── SKILL.md               # Instructions of the skill
│   │   ├── LICENSE.txt
│   │   ├── references/            # Detailed rules and examples
│   │   └── templates/             # Empty memory files to copy
│   │       ├── activities/        # Lists of activities
│   │       ├── activity/          # Files of one activity
│   │       └── knowledge/         # Long-term knowledge
│   │
│   ├── tools-for-diagrams/        # Draws technical diagrams
│   │   ├── SKILL.md
│   │   ├── LICENSE.txt
│   │   ├── THIRD_PARTY_LICENSES.md
│   │   ├── assets/                # HTML templates and examples
│   │   ├── references/            # One guide per diagram type, and more
│   │   └── scripts/               # Import, check and export diagrams
│   │
│   └── tools-for-documentation/   # Word, PowerPoint, Excel and PDF files
│       ├── SKILL.md
│       ├── LICENSE.txt
│       ├── THIRD_PARTY_LICENSES.md
│       ├── assets/                # Word template and starter script
│       ├── references/            # One guide per file format, and more
│       └── scripts/               # Read, edit and check files
│           ├── office/            # Tools for Office files
│           │   ├── helpers/       # Code for PowerPoint files
│           │   ├── schemas/       # Official Office schemas (XSD), in subfolders
│           │   └── validators/    # Check that a file is valid
│           └── templates/         # XML files for Word comments
│
├── docs/
│   └── development/
│       ├── agents/specs/          # Specification and diagram of the delivery loop
│       └── skills/specs/          # Specification of methods-for-memory
│
├── tests/
│   ├── tools-for-diagrams/        # Tests of this skill
│   └── tools-for-documentation/   # Tests of this skill
│
├── .claude/                       # Claude Code
│   ├── agents -> ../agents        # Link
│   ├── skills -> ../skills        # Link
│   └── settings.json              # Lets agents call other agents
├── .opencode/                     # OpenCode
│   ├── agents -> ../agents        # Link
│   ├── skills -> ../skills        # Link
│   └── opencode.json              # Lets agents call other agents
└── .github/                       # GitHub Copilot and VS Code
    ├── agents -> ../agents        # Link
    └── skills -> ../skills        # Link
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
- Add the author of the skill to the README.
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

## Nested subagents

In a delivery loop, the Orchestrator calls the Builder and the Analyzer.
Your tool must allow an agent to call other agents:

| Tool | What to do |
| --- | --- |
| Claude Code | Nothing: `.claude/settings.json` allows it. You must trust the folder. |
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
