# Contributing

## Layout

```
AGENTS.md               # Instructions for the default agent (the method)
CLAUDE.md -> AGENTS.md  # Claude Code reads CLAUDE.md, not AGENTS.md
agents/                 # Source of truth for agents (one Markdown file per agent)
skills/                 # Source of truth for skills (one folder per skill, with a SKILL.md)
docs/                   # Specifications
tests/                  # Tests of the skills
.claude/agents  -> ../agents     # Claude Code
.claude/skills  -> ../skills
.claude/settings.json            # Claude Code: how deep subagents can call subagents
.opencode/agents -> ../agents    # OpenCode
.opencode/skills -> ../skills
.opencode/opencode.json          # OpenCode: how deep subagents can call subagents
.github/agents  -> ../agents     # VS Code / GitHub Copilot
.github/skills  -> ../skills
```

Apart from `.claude/settings.json` and `.opencode/opencode.json`, the tool folders only contain
links, so a new agent or skill is picked up by every tool automatically.

## Rules

- All files are written in English.
- `AGENTS.md` holds only the method, so that it can be used as is in other projects. Rules specific
  to this repository go in this file.
- Always edit files in `agents/` and `skills/`, never through the tool folders.

## Agent format

`agents/<agent-name>.md`

```markdown
---
name: agent-name
description: What the agent does and when to use it.
---

System prompt of the agent.
```

- The frontmatter contains **only** `name` and `description`. Tool-specific fields (`tools`,
  `model`, `mode`, ...) are not portable and must not be added.
- `name` must match the file name (without `.md`). Claude Code requires it; VS Code / Copilot and
  OpenCode derive the name from the file name, so both stay consistent.
- The agent files name no model: the user chooses the models, and each call passes them.

## Skill format

`skills/<skill-name>/SKILL.md`

```markdown
---
name: skill-name
description: What the skill does and when to use it.
---

Instructions of the skill.
```

- The frontmatter contains **only** `name` and `description`.
- `name` must match the folder name (lowercase letters, digits and hyphens).
- Skills are named `guidelines-for-*`, `tools-for-*` or `methods-for-*`. A skill that adds a
  behaviour to the agent is a `methods-for-*`.
- Supporting files can be placed next to `SKILL.md` and referenced with relative paths.
- **License and author.** A skill ships with its `LICENSE.txt`, and the README names its author. Content
  taken from elsewhere needs a known license that allows it, and is credited in the skill's
  `THIRD_PARTY_LICENSES.md` and in `THIRD_PARTY_NOTICES.md`.
- **Self-contained.** A skill works with only its own folder: everything it references (scripts,
  templates, references, assets) lives inside it, it needs no network access, and it never mentions
  or depends on another skill.

## Tests

### Testing the skills

The tests create their files on the fly and need no network. Tests whose tools are missing are
skipped, with the reason.

```sh
python3 -m unittest discover -s tests/tools-for-documentation -v
python3 -m unittest discover -s tests/tools-for-diagrams -v
```

## Nested subagents

The Orchestrator calls other agents from inside a subagent. When a tool does not allow it, the
Orchestrator returns a dispatch schedule that the default agent runs instead.

- **Claude Code** allows it by default, unless `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` is set to `1`,
  as was the case in the Claude Code cloud environment where the harness was tested.
  `.claude/settings.json` sets it to `2`. This allows two layers of subagents below the default
  agent: the Orchestrator, then the Builder and the Analyzer, which cannot call further agents.
  A project that reuses the harness needs this file too. It has limits:
  - the folder must be trusted for the setting to apply;
  - the cloud threads of a claude.ai project ignore it.
- **OpenCode** does not allow it by default. `.opencode/opencode.json` sets `subagent_depth` to `2`,
  for the same two layers. OpenCode 1.19.6 reads this file, or an `opencode.json` at the root, but
  not a `.opencode.json`.
- **Copilot CLI** allows it by default, so the harness has no settings file for it. Its limit,
  `subagents.maxDepth`, can only be changed in the user's own settings: Copilot CLI 1.0.129 refuses
  it in a repository's `.github/copilot/settings.json`.
- **VS Code / Copilot** needs the `chat.subagents.allowInvocationsFromSubagents` setting.

## Symbolic links on Windows

The links are committed as Git symlinks. On Windows, enable Developer Mode (or run as administrator)
and clone with:

```sh
git clone -c core.symlinks=true https://github.com/chabrioche/generic-agentic-harness.git
```
