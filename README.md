# Harness

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Claude Code](https://img.shields.io/badge/Claude_Code-ready-D97757.svg)
![GitHub Copilot](https://img.shields.io/badge/GitHub_Copilot-ready-24292F.svg)
![OpenCode](https://img.shields.io/badge/OpenCode-ready-555555.svg)

A set of instructions, agents and skills for coding assistants, where **you decide** how each
change is planned and carried out. Written once, shared by every tool.

## How it works

Before changing a file, the assistant asks you two questions:

1. **Who writes the plan?** The Analyzer, the assistant itself, or no plan.
2. **Who carries it out?** The assistant itself, or a *delivery loop*, where every build and every
   fix is reviewed.

It gives the cost of each option and never picks for you.
With no plan, it makes the change directly and skips the second question.

| Agent | Role |
| --- | --- |
| [`analyzer`](agents/analyzer.md) | Explains code, writes plans, reviews the work. Changes no file. |
| [`builder`](agents/builder.md) | Carries out one task of the plan, or fixes it after a review. |
| [`orchestrator`](agents/orchestrator.md) | Runs the delivery loop. Writes no code. |

See the [flow diagram](docs/development/agents/specs/harness-flow.svg) or the
[full specification](docs/development/agents/specs/delivery-loop-specs.md).

## Skills

| Skill | Use it to | Author | License |
| --- | --- | --- | --- |
| [`methods-for-memory`](skills/methods-for-memory/SKILL.md) | Keep plans, decisions and knowledge from one session to the next | [chabrioche](https://github.com/chabrioche) | [MIT](skills/methods-for-memory/LICENSE.txt) |
| [`tools-for-diagrams`](skills/tools-for-diagrams/SKILL.md) | Draw technical diagrams, for software and hardware | [Cathryn Lavery](https://github.com/cathrynlavery/diagram-design), adapted by chabrioche | [MIT](skills/tools-for-diagrams/LICENSE.txt) |
| [`tools-for-documentation`](skills/tools-for-documentation/SKILL.md) | Create, read and edit Word, PowerPoint, Excel and PDF files | [Anthropic](https://github.com/anthropics/skills), adapted by chabrioche | [Apache 2.0](skills/tools-for-documentation/LICENSE.txt) |

## Getting started

Clone the repository, then copy the harness into your project:

```sh
git clone https://github.com/chabrioche/generic-agentic-harness.git
cd generic-agentic-harness
cp -RP AGENTS.md CLAUDE.md agents skills .claude .opencode /path/to/your-project/
mkdir -p /path/to/your-project/.github
cp -RP .github/agents .github/skills /path/to/your-project/.github/
```

This replaces files with the same name, such as an existing `AGENTS.md`.
Then open your project in your tool and ask for a change.

- **VS Code / GitHub Copilot:** turn on `chat.subagents.allowInvocationsFromSubagents` for delivery
  loops.
- **Windows:** the tool folders are symbolic links, which need
  [one more step](CONTRIBUTING.md#symbolic-links-on-windows).

## Contributing

The layout, the file formats and the tests are in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE), except for two skills built on others' work, which keep their own license:
`tools-for-documentation` (Anthropic, Apache 2.0) and `tools-for-diagrams` (Cathryn Lavery, MIT).
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists every source and what was changed.
